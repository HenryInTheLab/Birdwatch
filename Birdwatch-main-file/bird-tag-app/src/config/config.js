// src/config/config.js - Environment configuration
const config = {
  // Cognito Configuration
  cognito: {
    region: "us-east-1",
    userPoolId: "us-east-1_7ainFR1jh",
    clientId: "69vf474cnk0eo3o2vgq811lt60"
  },
  
  // API Gateway Configuration - UPDATE THIS WITH YOUR ACTUAL API URL
  api: {
    baseURL: process.env.REACT_APP_API_GATEWAY_URL || "https://your-api-id.execute-api.us-east-1.amazonaws.com/prod"
  },
  
  // S3 Configuration (for file uploads)
  s3: {
    region: "us-east-1",
    bucket: process.env.REACT_APP_S3_BUCKET || "your-s3-bucket-name"
  }
};

export default config;