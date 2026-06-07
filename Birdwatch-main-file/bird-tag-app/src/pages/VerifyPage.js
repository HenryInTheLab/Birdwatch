// src/pages/VerifyPage.js
import React, { useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

const VerifyPage = () => {
  const [verificationCode, setVerificationCode] = useState('');
  const { confirmSignUp, loading, error } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  
  const email = location.state?.email;

  // If no email is provided, redirect to signup
  if (!email) {
    navigate('/signup');
    return null;
  }

  const handleSubmit = async (e) => {
    e.preventDefault();
    const result = await confirmSignUp(email, verificationCode);
    
    if (result.success) {
        
      navigate('/signin', { 
        state: { 
          message: 'Email verified successfully! You can now sign in.' 
        } 
      });
    }
  };

  return (
    <div className="auth-container">
      <div className="auth-form">
        <h2>Verify Your Email</h2>
        <p>We've sent a verification code to <strong>{email}</strong></p>
        
        {error && <div className="error">{error}</div>}
        
        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label htmlFor="verificationCode">Verification Code:</label>
            <input
              type="text"
              id="verificationCode"
              value={verificationCode}
              onChange={(e) => setVerificationCode(e.target.value)}
              required
              placeholder="Enter 6-digit code"
              maxLength="6"
            />
          </div>
          
          <button type="submit" disabled={loading} className="auth-button">
            {loading ? 'Verifying...' : 'Verify Email'}
          </button>
        </form>
        
        <p>
          Didn't receive the code?{' '}
          <Link to="/signup" className="link-button">
            Back to Sign Up
          </Link>
        </p>
      </div>
    </div>
  );
};

export default VerifyPage;