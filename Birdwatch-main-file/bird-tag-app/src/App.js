// App.js - Complete App with Router and Password Reset
import React from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { useAuth } from './context/AuthContext';

// Import pages
import SignInPage from './pages/SignInPage';
import SignUpPage from './pages/SignUpPage';
import VerifyPage from './pages/VerifyPage';
import ForgotPasswordPage from './pages/ForgotPasswordPage';
import { ResetPasswordPage } from './pages/ResetPasswordPage';
import DashboardPage, { 
  DashboardHome, 
  ProfilePage 
} from './pages/DashboardPage';
import ProtectedRoute from './components/ProtectedRoute';
import UploadPage from './pages/dashboard/UploadPage';
import TestUploader from './pages/TestUploader';
import SpeciesSubscription from './pages/dashboard/SpeciesSubscription';
import { QueriesPage } from './pages/dashboard/QueriesPage';

// Loading component
const LoadingScreen = () => (
  <div className="loading-container">
    <div className="loading-spinner"></div>
    <div>Loading...</div>
  </div>
);

// Public route wrapper (redirects authenticated users)
const PublicRoute = ({ children }) => {
  const { user } = useAuth();
  
  if (user) {
    return <Navigate to="/dashboard" replace />;
  }
  
  return children;
};

function App() {
  const { loading } = useAuth();

  if (loading) {
    return <LoadingScreen />;
  }

  return (
    <Router>
      <div className="App">
        <Routes>
          {/* Public authentication routes */}
          <Route 
            path="/signin" 
            element={
              <PublicRoute>
                <SignInPage />
              </PublicRoute>
            } 
          />
          <Route 
            path="/signup" 
            element={
              <PublicRoute>
                <SignUpPage />
              </PublicRoute>
            } 
          />
          <Route 
            path="/verify" 
            element={
              <PublicRoute>
                <VerifyPage />
              </PublicRoute>
            } 
          />
          <Route 
            path="/forgot-password" 
            element={
              <PublicRoute>
                <ForgotPasswordPage />
              </PublicRoute>
            } 
          />
          <Route 
            path="/reset-password" 
            element={
              <PublicRoute>
                <ResetPasswordPage />
              </PublicRoute>
            } 
          />

          {/* Protected dashboard routes */}
          <Route 
            path="/dashboard" 
            element={
              <ProtectedRoute>
                <DashboardPage />
              </ProtectedRoute>
            }
          >
            {/* Nested dashboard routes */}
            <Route index element={<DashboardHome />} />
            <Route path="upload" element={<UploadPage />} />
            <Route path="species-subscription" element={<SpeciesSubscription />} />
            <Route path="queries" element={<QueriesPage />} />
            <Route path="profile" element={<ProfilePage />} />
          </Route>

          {/* Default redirects */}
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="*" element={<Navigate to="/signin" replace />} />
          <Route path="/test" elemen={<TestUploader/>} />
        </Routes>
      </div>
    </Router>
  );
}

export default App;