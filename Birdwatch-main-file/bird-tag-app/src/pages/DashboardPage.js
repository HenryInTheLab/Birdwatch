// src/pages/DashboardPage.js
import React from 'react';
import { useAuth } from '../context/AuthContext';
import { Outlet, Link, useLocation } from 'react-router-dom';

const DashboardPage = () => {
  const { user, signOut } = useAuth();
  const location = useLocation();

  const handleSignOut = async () => {
    await signOut();
  };

  const isActive = (path) => location.pathname === path;

  return (
    <div className="dashboard">
      <header className="dashboard-header">
        <h1>Welcome, {user?.firstName} {user?.lastName}!</h1>
        <nav className="dashboard-nav">
          <Link 
            to="/dashboard" 
            className={`nav-link ${isActive('/dashboard') ? 'active' : ''}`}
          >
            Home
          </Link>
          <Link 
            to="/dashboard/upload" 
            className={`nav-link ${isActive('/dashboard/upload') ? 'active' : ''}`}
          >
            Upload
          </Link>
          <Link 
            to="/dashboard/species-subscription" 
            className={`nav-link ${isActive('/dashboard/species-subscription') ? 'active' : ''}`}
          >
            Species Subscription
          </Link>
          <Link 
            to="/dashboard/queries" 
            className={`nav-link ${isActive('/dashboard/queries') ? 'active' : ''}`}
          >
            Queries
          </Link>
          <Link 
            to="/dashboard/profile" 
            className={`nav-link ${isActive('/dashboard/profile') ? 'active' : ''}`}
          >
            Profile
          </Link>
        </nav>
        <button onClick={handleSignOut} className="sign-out-button">
          Sign Out
        </button>
      </header>
      
      <main className="dashboard-main">
        <Outlet />
      </main>
    </div>
  );
};

// src/pages/DashboardHome.js
export const DashboardHome = () => {
  const { user } = useAuth();

  return (
    <div>
      <section className="dashboard-section">
        <h2>Dashboard Overview</h2>
        <div className="stats-grid">
          <div className="stat-card">
            <h3>Files Uploaded</h3>
            <p className="stat-number">0</p>
          </div>
          <div className="stat-card">
            <h3>Queries Submitted</h3>
            <p className="stat-number">0</p>
          </div>
          <div className="stat-card">
            <h3>Account Status</h3>
            <p className="stat-status">
              {user?.emailVerified ? 'Verified' : 'Unverified'}
            </p>
          </div>
        </div>
      </section>

      <section className="dashboard-section">
        <h2>Quick Actions</h2>
        <div className="action-buttons">
          <Link to="/dashboard/upload" className="action-button">
            Upload New File
          </Link>
          <Link to="/dashboard/queries" className="action-button">
            Submit Query
          </Link>
        </div>
      </section>
    </div>
  );
};

// src/pages/UploadPage.js
export const UploadPage = () => {
  const [file, setFile] = React.useState(null);
  const [uploadStatus, setUploadStatus] = React.useState('');
  const { getAccessToken } = useAuth();

  const handleFileUpload = async () => {
    if (!file) return;
    
    setUploadStatus('Uploading...');
    try {
      // TODO: Implement file upload to S3 with authentication
      const token = getAccessToken();
      console.log('Would upload file with token:', token);
      
      // Simulate upload delay
      await new Promise(resolve => setTimeout(resolve, 2000));
      
      setUploadStatus('Upload successful!');
      setFile(null);
    } catch (error) {
      setUploadStatus('Upload failed: ' + error.message);
    }
  };

  return (
    <section className="dashboard-section">
      <h2>File Upload</h2>
      <div className="upload-container">
        <div className="upload-area">
          <input
            type="file"
            onChange={(e) => setFile(e.target.files[0])}
            className="file-input"
            accept=".csv,.xlsx,.json"
          />
          {file && (
            <div className="file-info">
              <p><strong>Selected file:</strong> {file.name}</p>
              <p><strong>Size:</strong> {(file.size / 1024 / 1024).toFixed(2)} MB</p>
            </div>
          )}
        </div>
        
        <button 
          onClick={handleFileUpload} 
          disabled={!file}
          className="upload-button"
        >
          Upload File
        </button>
        
        {uploadStatus && (
          <div className={`upload-status ${uploadStatus.includes('successful') ? 'success' : ''}`}>
            {uploadStatus}
          </div>
        )}
      </div>
    </section>
  );
};

// src/pages/ProfilePage.js
export const ProfilePage = () => {
  const { user } = useAuth();

  return (
    <section className="dashboard-section">
      <h2>User Profile</h2>
      <div className="profile-info">
        <div className="profile-field">
          <label>First Name:</label>
          <span>{user?.firstName}</span>
        </div>
        <div className="profile-field">
          <label>Last Name:</label>
          <span>{user?.lastName}</span>
        </div>
        <div className="profile-field">
          <label>Email:</label>
          <span>{user?.email}</span>
        </div>
        <div className="profile-field">
          <label>Email Verified:</label>
          <span className={user?.emailVerified ? 'verified' : 'unverified'}>
            {user?.emailVerified ? 'Yes' : 'No'}
          </span>
        </div>
      </div>
    </section>
  );
};

export default DashboardPage;