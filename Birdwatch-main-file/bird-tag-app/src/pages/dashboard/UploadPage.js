// src/pages/dashboard/UploadPage.js
import React from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import FileUploader from '../../components/upload/FileUploader';

const UploadPage = () => {
  const { user, signOut } = useAuth();

  const handleSignOut = async () => {
    await signOut();
  };

  const headerStyle = {
    backgroundColor: 'white',
    boxShadow: '0 1px 3px rgba(0, 0, 0, 0.1)',
    padding: '20px 0'
  };

  const containerStyle = {
    maxWidth: '1200px',
    margin: '0 auto',
    padding: '0 20px'
  };

  const headerContentStyle = {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center'
  };

  const buttonStyle = {
    backgroundColor: '#DC2626',
    color: 'white',
    padding: '8px 16px',
    border: 'none',
    borderRadius: '6px',
    cursor: 'pointer',
    textDecoration: 'none',
    fontSize: '14px',
    transition: 'background-color 0.2s'
  };

  const navButtonStyle = {
    backgroundColor: '#3B82F6',
    color: 'white',
    padding: '8px 16px',
    border: 'none',
    borderRadius: '6px',
    cursor: 'pointer',
    textDecoration: 'none',
    fontSize: '14px',
    marginRight: '10px',
    display: 'inline-block'
  };

  return (
    <div style={{ minHeight: '100vh', backgroundColor: '#F9FAFB' }}>
      {/* Header */}
      <header style={headerStyle}>
        <div style={containerStyle}>
          <div style={headerContentStyle}>
            <div>
              <h1 style={{ fontSize: '28px', fontWeight: 'bold', color: '#111827', margin: '0 0 8px 0' }}>
                File Upload
              </h1>
              <p style={{ color: '#6B7280', margin: 0 }}>
                Upload your images, videos, and audio files
              </p>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
              <Link to="/dashboard" style={navButtonStyle}>
                ← Back to Dashboard
              </Link>
              <span style={{ fontSize: '14px', color: '#6B7280' }}>
                Welcome, {user?.firstName}
              </span>
              <button
                onClick={handleSignOut}
                style={buttonStyle}
                onMouseOver={(e) => e.target.style.backgroundColor = '#B91C1C'}
                onMouseOut={(e) => e.target.style.backgroundColor = '#DC2626'}
              >
                Sign Out
              </button>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main style={containerStyle}>
        <div style={{ paddingTop: '24px' }}>
          <FileUploader />
        </div>
      </main>
    </div>
  );
};

export default UploadPage;