// Enhanced authService.js with token refresh capability
import {
  CognitoIdentityProviderClient,
  SignUpCommand,
  ConfirmSignUpCommand,
  InitiateAuthCommand,
  GetUserCommand,
  GlobalSignOutCommand,
  ForgotPasswordCommand,
  ConfirmForgotPasswordCommand
} from "@aws-sdk/client-cognito-identity-provider";
import config from '../config/config';

class AuthService {
  constructor() {
    this.client = new CognitoIdentityProviderClient({
      region: config.cognito.region
    });
    this.userPoolId = config.cognito.userPoolId;
    this.clientId = config.cognito.clientId;
    this.accessToken = localStorage.getItem('accessToken');
  }

  // Token validation helper
  isTokenExpired(token) {
    if (!token) return true;
    
    try {
      const payload = JSON.parse(atob(token.split('.')[1]));
      const currentTime = Math.floor(Date.now() / 1000);
      // Add 5 minute buffer before actual expiry
      return payload.exp < (currentTime + 300);
    } catch (error) {
      return true;
    }
  }

  // Get token info for debugging
  getTokenInfo(token) {
    if (!token) return null;
    
    try {
      const payload = JSON.parse(atob(token.split('.')[1]));
      return {
        exp: payload.exp,
        iat: payload.iat,
        expiresAt: new Date(payload.exp * 1000),
        issuedAt: new Date(payload.iat * 1000),
        timeUntilExpiry: payload.exp - Math.floor(Date.now() / 1000),
        tokenUse: payload.token_use, // 'access' or 'id'
        sub: payload.sub
      };
    } catch (error) {
      return null;
    }
  }

  // Refresh tokens using refresh token
  async refreshTokens() {
    try {
      const refreshToken = localStorage.getItem('refreshToken');
      if (!refreshToken) {
        throw new Error('No refresh token available');
      }

      console.log('Refreshing tokens...');

      const command = new InitiateAuthCommand({
        ClientId: this.clientId,
        AuthFlow: "REFRESH_TOKEN_AUTH",
        AuthParameters: {
          REFRESH_TOKEN: refreshToken
        }
      });

      const response = await this.client.send(command);
      const { AccessToken, IdToken } = response.AuthenticationResult;

      // Update stored tokens
      localStorage.setItem('accessToken', AccessToken);
      localStorage.setItem('idToken', IdToken);
      this.accessToken = AccessToken;

      console.log('Tokens refreshed successfully');
      return {
        success: true,
        accessToken: AccessToken,
        idToken: IdToken
      };

    } catch (error) {
      console.error('Token refresh failed:', error);
      // If refresh fails, user needs to sign in again
      await this.signOut();
      return {
        success: false,
        error: error.message
      };
    }
  }

  // Get valid access token (refresh if needed)
  async getValidAccessToken() {
    let accessToken = this.getAccessToken();
    
    if (!accessToken || this.isTokenExpired(accessToken)) {
      console.log('Access token expired or missing, refreshing...');
      const refreshResult = await this.refreshTokens();
      if (refreshResult.success) {
        accessToken = refreshResult.accessToken;
      } else {
        return null;
      }
    }
    
    return accessToken;
  }

  getEmailFromIdToken() {
    try {
      const idToken = this.getIdToken();
      if (!idToken) return null;

      const payload = JSON.parse(atob(idToken.split('.')[1]));
      return payload.email || payload['cognito:username'] || null;
    } catch (error) {
      console.error('Error parsing ID token for email:', error);
      return null;
    }
  }

  async getUserEmail() {
    // Try ID token first (fastest)
    const emailFromToken = this.getEmailFromIdToken();
    if (emailFromToken) {
      return emailFromToken;
    }

    // Fallback to full user info
    const user = await this.getCurrentUser();
    return user?.email || null;
  }

  // Get valid ID token (refresh if needed)
  async getValidIdToken() {
    let idToken = this.getIdToken();
    
    if (!idToken || this.isTokenExpired(idToken)) {
      console.log('ID token expired or missing, refreshing...');
      const refreshResult = await this.refreshTokens();
      if (refreshResult.success) {
        idToken = refreshResult.idToken;
      } else {
        return null;
      }
    }
    
    return idToken;
  }

  // Register new user
  async signUp(email, password, firstName, lastName) {
    try {
      const command = new SignUpCommand({
        ClientId: this.clientId,
        Username: email,
        Password: password,
        UserAttributes: [
          {
            Name: "email",
            Value: email
          },
          {
            Name: "given_name",
            Value: firstName
          },
          {
            Name: "family_name",
            Value: lastName
          }
        ]
      });

      const response = await this.client.send(command);
      return {
        success: true,
        userSub: response.UserSub,
        message: "Registration successful! Please check your email for verification code."
      };
    } catch (error) {
      return {
        success: false,
        error: error.message
      };
    }
  }

  // Confirm registration with verification code
async confirmSignUp(email, confirmationCode) {
  try {
    console.log('🔄 Starting email confirmation process...');
    
    // Step 1: Confirm email with Cognito
    const command = new ConfirmSignUpCommand({
      ClientId: this.clientId,
      Username: email,
      ConfirmationCode: confirmationCode
    });

    await this.client.send(command);
    console.log('✅ Email confirmation successful');

    // Step 2: Generate UUID for the verified user
    console.log('🔄 Generating UUID for verified user...');
    
    try {
      // Import apiService (you'll need to add this import at the top)
      const apiService = await import('../services/apiService');
      const uuidResult = await apiService.default.generateUserUUID(email);
      
      if (uuidResult.success) {
        console.log('✅ UUID generation successful:', uuidResult.uuid);
        return {
          success: true,
          message: "Email verified and account setup completed successfully!",
          uuid: uuidResult.uuid,
          setupComplete: true
        };
      } else {
        console.warn('⚠️ UUID generation failed:', uuidResult.error);
        // Email verified but UUID failed - still return success
        return {
          success: true,
          message: "Email verified successfully! Account setup will complete in the background.",
          uuid: null,
          setupComplete: false,
          setupError: uuidResult.error
        };
      }
      
    } catch (uuidError) {
      console.error('💥 UUID generation error:', uuidError);
      // Email verified but UUID process crashed - still return success
      return {
        success: true,
        message: "Email verified successfully! Please contact support if you experience any issues.",
        uuid: null,
        setupComplete: false,
        setupError: uuidError.message
      };
    }

  } catch (error) {
    console.error('❌ Email confirmation failed:', error);
    return {
      success: false,
      error: error.message
    };
  }
}

  // Sign in user
  async signIn(email, password) {
    try {
      const command = new InitiateAuthCommand({
        ClientId: this.clientId,
        AuthFlow: "USER_PASSWORD_AUTH",
        AuthParameters: {
          USERNAME: email,
          PASSWORD: password
        }
      });

      const response = await this.client.send(command);
      
      if (response.ChallengeName === 'NEW_PASSWORD_REQUIRED') {
        return {
          success: false,
          challenge: 'NEW_PASSWORD_REQUIRED',
          session: response.Session,
          message: "Please set a new password"
        };
      }

      // Store tokens
      const { AccessToken, IdToken, RefreshToken } = response.AuthenticationResult;
      localStorage.setItem('accessToken', AccessToken);
      localStorage.setItem('idToken', IdToken);
      localStorage.setItem('refreshToken', RefreshToken);
      
      this.accessToken = AccessToken;

      // Debug token info
      console.log('=== SIGN IN TOKEN INFO ===');
      console.log('Access Token Info:', this.getTokenInfo(AccessToken));
      console.log('ID Token Info:', this.getTokenInfo(IdToken));

      // Get user info
      const userInfo = await this.getCurrentUser();
      return {
        success: true,
        tokens: response.AuthenticationResult,
        user: userInfo,
        message: "Sign in successful!"
      };
    } catch (error) {
      return {
        success: false,
        error: error.message
      };
    }
  }

  // Get current user info (with token refresh)
  async getCurrentUser() {
    try {
      const accessToken = await this.getValidAccessToken();
      if (!accessToken) {
        return null;
      }

      const command = new GetUserCommand({
        AccessToken: accessToken
      });

      const response = await this.client.send(command);
      
      // Parse user attributes
      const attributes = {};
      response.UserAttributes.forEach(attr => {
        attributes[attr.Name] = attr.Value;
      });

      return {
        username: response.Username,
        email: attributes.email,
        firstName: attributes.given_name,
        lastName: attributes.family_name,
        emailVerified: attributes.email_verified === 'true'
      };
    } catch (error) {
      console.error('Error getting current user:', error);
      this.signOut(); // Clear invalid tokens
      return null;
    }
  }

  // Sign out user
  async signOut() {
    try {
      if (this.accessToken) {
        const command = new GlobalSignOutCommand({
          AccessToken: this.accessToken
        });
        await this.client.send(command);
      }
    } catch (error) {
      console.error('Error during sign out:', error);
    } finally {
      // Clear local storage
      localStorage.removeItem('accessToken');
      localStorage.removeItem('idToken');
      localStorage.removeItem('refreshToken');
      this.accessToken = null;
    }
  }

  // Check if user is authenticated
  isAuthenticated() {
    const accessToken = this.getAccessToken();
    return !!accessToken && !this.isTokenExpired(accessToken);
  }

  // Get access token for API calls
  getAccessToken() {
    return this.accessToken || localStorage.getItem('accessToken');
  }

  // Get ID token
  getIdToken() {
    return localStorage.getItem('idToken');
  }

  // Request password reset
  async forgotPassword(email) {
    try {
      const command = new ForgotPasswordCommand({
        ClientId: this.clientId,
        Username: email
      });

      await this.client.send(command);
      return {
        success: true,
        message: "Password reset code sent to your email."
      };
    } catch (error) {
      return {
        success: false,
        error: error.message
      };
    }
  }

  // Confirm password reset with code
  async confirmForgotPassword(email, confirmationCode, newPassword) {
    try {
      const command = new ConfirmForgotPasswordCommand({
        ClientId: this.clientId,
        Username: email,
        ConfirmationCode: confirmationCode,
        Password: newPassword
      });

      await this.client.send(command);
      return {
        success: true,
        message: "Password reset successful! You can now sign in with your new password."
      };
    } catch (error) {
      return {
        success: false,
        error: error.message
      };
    }
  }
}

export default new AuthService();