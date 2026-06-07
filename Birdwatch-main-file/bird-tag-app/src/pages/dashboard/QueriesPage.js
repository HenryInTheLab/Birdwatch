import React from "react";
import { useAuth } from "../../context/AuthContext";

// src/pages/QueriesPage.js
export const QueriesPage = () => {
  const [query, setQuery] = React.useState('');
  const [selectedOperation, setSelectedOperation] = React.useState('');
  const [results, setResults] = React.useState([]);
  const { getAccessToken } = useAuth();

  // Query operation options with shortened names
  const queryOptions = [
    { id: 'find-tags-get', label: 'Find by Tags (GET)', description: 'Find images and videos based on tags using GET method' },
    { id: 'find-tags-post', label: 'Find by Tags (POST)', description: 'Find images and videos based on tags using POST method' },
    { id: 'find-species', label: 'Find by Species', description: 'Find files based on bird species' },
    { id: 'find-thumbnail', label: 'Find by Thumbnail', description: 'Find files based on thumbnail URL' },
    { id: 'find-file-tags', label: 'Find File Tags', description: 'Find files based on the tags of a file' },
    { id: 'bulk-tagging', label: 'Bulk Tag Management', description: 'Manual addition or removal of tags with bulk tagging' },
    { id: 'delete-files', label: 'Delete Files', description: 'Delete files from the system' }
  ];

  const handleSubmitQuery = async () => {
    if (!query.trim() || !selectedOperation) return;
    
    try {
      const token = getAccessToken();
      console.log('Would submit query with token:', token);
      console.log('Selected operation:', selectedOperation);
      console.log('Query:', query);
      
      // TODO: Implement actual query submission to Lambda based on selectedOperation
      // Simulate query execution
      await new Promise(resolve => setTimeout(resolve, 1000));
      
      const selectedOption = queryOptions.find(opt => opt.id === selectedOperation);
      
      const newResult = {
        id: Date.now(),
        operation: selectedOption?.label || selectedOperation,
        query: query,
        timestamp: new Date().toLocaleString(),
        status: 'Completed',
        results: `Sample results for ${selectedOption?.label} operation would appear here`
      };
      
      setResults([newResult, ...results]);
      setQuery('');
      setSelectedOperation('');
    } catch (error) {
      console.error('Query failed:', error);
    }
  };

  return (
    <section className="dashboard-section">
      <h2>Submit Query</h2>
      
      {/* Operation Selection */}
      <div className="operation-selection">
        <h3>Select Operation</h3>
        <div className="radio-group">
          {queryOptions.map(option => (
            <div key={option.id} className="radio-option">
              <label className="radio-label">
                <input
                  type="radio"
                  name="operation"
                  value={option.id}
                  checked={selectedOperation === option.id}
                  onChange={(e) => setSelectedOperation(e.target.value)}
                  className="radio-input"
                />
                <span className="radio-text">
                  <strong>{option.label}</strong>
                  <small className="radio-description">{option.description}</small>
                </span>
              </label>
            </div>
          ))}
        </div>
      </div>

      {/* Query Input */}
      <div className="query-container">
        <h3>Query Details</h3>
        <textarea
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={selectedOperation ? 
            `Enter your query details for ${queryOptions.find(opt => opt.id === selectedOperation)?.label}...` :
            "Select an operation above, then enter your query details..."
          }
          className="query-input"
          rows={4}
          disabled={!selectedOperation}
        />
        <button 
          onClick={handleSubmitQuery}
          disabled={!query.trim() || !selectedOperation}
          className="query-button"
        >
          Submit Query
        </button>
      </div>

      {/* Results Section */}
      <div className="results-section">
        <h3>Query History</h3>
        {results.length === 0 ? (
          <p>No queries submitted yet.</p>
        ) : (
          <div className="results-list">
            {results.map(result => (
              <div key={result.id} className="result-item">
                <div className="result-header">
                  <span className="result-timestamp">{result.timestamp}</span>
                  <span className="result-operation">{result.operation}</span>
                  <span className={`result-status ${result.status.toLowerCase()}`}>
                    {result.status}
                  </span>
                </div>
                <div className="result-query">
                  <strong>Query:</strong> {result.query}
                </div>
                <div className="result-data">{result.results}</div>
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  );
};