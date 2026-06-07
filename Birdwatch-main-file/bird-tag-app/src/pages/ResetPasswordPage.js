
// src/pages/ResetPasswordPage.js  
import React, { useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export const ResetPasswordPage = () => {
  const [formData, setFormData] = useState({
    confirmationCode: '',
    newPassword: '',
    confirmPassword: ''
  });
  const [passwordError, setPasswordError] = useState('');
  const { confirmForgotPassword, loading, error } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  
  const email = location.state?.email;

  // If no email is provided, redirect to forgot password
  if (!email) {
    navigate('/forgot-password');
    return null;
  }

  const handleSubmit = async (e) => {
    e.preventDefault();
    setPasswordError('');
    
    // Validate passwords match
    if (formData.newPassword !== formData.confirmPassword) {
      setPasswordError('Passwords do not match');
      return;
    }

    // Validate password length
    if (formData.newPassword.length < 8) {
      setPasswordError('Password must be at least 8 characters');
      return;
    }

    const result = await confirmForgotPassword(
      email, 
      formData.confirmationCode, 
      formData.newPassword
    );
    
    if (result.success) {
      navigate('/signin', { 
        state: { 
          message: 'Password reset successfully! Please sign in with your new password.' 
        } 
      });
    }
  };

  const handleChange = (e) => {
    setFormData({
      ...formData,
      [e.target.name]: e.target.value
    });
    
    // Clear password error when user types
    if (passwordError && (e.target.name === 'newPassword' || e.target.name === 'confirmPassword')) {
      setPasswordError('');
    }
  };

  return (
    <div className="auth-container">
      <div className="auth-form">
        <h2>Reset Password</h2>
        <p>Enter the verification code sent to <strong>{email}</strong> and your new password.</p>
        
        {error && <div className="error">{error}</div>}
        {passwordError && <div className="error">{passwordError}</div>}
        
        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label htmlFor="confirmationCode">Verification Code:</label>
            <input
              type="text"
              id="confirmationCode"
              name="confirmationCode"
              value={formData.confirmationCode}
              onChange={handleChange}
              required
              placeholder="Enter 6-digit code"
              maxLength="6"
            />
          </div>
          
          <div className="form-group">
            <label htmlFor="newPassword">New Password:</label>
            <input
              type="password"
              id="newPassword"
              name="newPassword"
              value={formData.newPassword}
              onChange={handleChange}
              required
              minLength="8"
              placeholder="Enter new password"
            />
          </div>
          
          <div className="form-group">
            <label htmlFor="confirmPassword">Confirm New Password:</label>
            <input
              type="password"
              id="confirmPassword"
              name="confirmPassword"
              value={formData.confirmPassword}
              onChange={handleChange}
              required
              minLength="8"
              placeholder="Confirm new password"
            />
          </div>
          
          <button type="submit" disabled={loading} className="auth-button">
            {loading ? 'Resetting Password...' : 'Reset Password'}
          </button>
        </form>
        
        <p>
          Didn't receive the code?{' '}
          <Link to="/forgot-password" className="link-button">
            Request New Code
          </Link>
        </p>
      </div>
    </div>
  );
};