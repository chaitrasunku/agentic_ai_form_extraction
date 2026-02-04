import React, { useState, useEffect } from 'react';
import DocumentViewer from './components/DocumentViewer';
import FormPanel from './components/FormPanel';
import AgentMessage from './components/AgentMessage';
import { Upload, FileText, Bot } from 'lucide-react';
import axios from 'axios';

function App() {
  const [documentData, setDocumentData] = useState(null);
  const [selectedSection, setSelectedSection] = useState(null);
  const [agentMessage, setAgentMessage] = useState(null);
  const [formData, setFormData] = useState({});
  const [confidenceMap, setConfidenceMap] = useState({});
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    // Load sample document on mount
    loadSampleDocument();
  }, []);

  const loadSampleDocument = async () => {
    try {
      setIsLoading(true);
      // Create a mock file upload
      const mockFile = new File([''], 'sample.pdf', { type: 'application/pdf' });
      const formData = new FormData();
      formData.append('file', mockFile);
      
      const response = await axios.post('/uploadDocument', formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });
      
      setDocumentData(response.data);
      setFormData(response.data.extracted_data);
      setConfidenceMap(response.data.confidence_scores);
      
      setAgentMessage({
        type: 'info',
        message: 'Document loaded successfully. Review extracted data for accuracy.',
        section: 'Document Analysis'
      });
    } catch (error) {
      console.error('Error loading sample document:', error);
      setAgentMessage({
        type: 'error',
        message: 'Failed to load sample document. Please try uploading a PDF.',
        section: 'System Error'
      });
    } finally {
      setIsLoading(false);
    }
  };

  const handleFileUpload = async (event) => {
    const file = event.target.files[0];
    if (!file) return;

    if (!file.type.includes('pdf')) {
      setAgentMessage({
        type: 'error',
        message: 'Please upload a PDF file only.',
        section: 'Upload Error'
      });
      return;
    }

    try {
      setIsLoading(true);
      const formData = new FormData();
      formData.append('file', file);
      
      const response = await axios.post('/uploadDocument', formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });
      
      setDocumentData(response.data);
      setFormData(response.data.extracted_data);
      setConfidenceMap(response.data.confidence_scores);
      setSelectedSection(null);
      
      setAgentMessage({
        type: 'success',
        message: 'PDF uploaded and processed successfully. Review extracted data for accuracy.',
        section: 'Document Upload'
      });
    } catch (error) {
      console.error('Error uploading document:', error);
      setAgentMessage({
        type: 'error',
        message: 'Failed to upload and process document. Please try again.',
        section: 'Upload Error'
      });
    } finally {
      setIsLoading(false);
    }
  };

  const handleBoundingBoxClick = async (section) => {
    setSelectedSection(section);
    
    try {
      const response = await axios.get(`/getBoundingBoxInfo/${encodeURIComponent(section)}`);
      
      setAgentMessage({
        type: 'info',
        message: `Selected section: ${section}. Related fields highlighted on the right.`,
        section: section
      });
    } catch (error) {
      console.error('Error getting bounding box info:', error);
    }
  };

  const handleFieldChange = async (fieldName, oldValue, newValue) => {
    if (oldValue === newValue) return;

    try {
      const response = await axios.post('/learnCorrection', {
        field_name: fieldName,
        old_value: oldValue,
        new_value: newValue,
        folio_number: formData.folio_number
      });

      // Update form data with corrected values
      const updatedFormData = { ...formData };
      response.data.updated_fields.forEach(field => {
        updatedFormData[field.field] = field.value;
      });
      setFormData(updatedFormData);

      // Update confidence scores
      setConfidenceMap(prev => ({
        ...prev,
        ...response.data.confidence_map
      }));

      // Show agent message
      setAgentMessage({
        type: response.data.agent_action === 'validation_error' ? 'warning' : 'success',
        message: response.data.message_to_user,
        section: response.data.section
      });

    } catch (error) {
      console.error('Error learning from correction:', error);
      setAgentMessage({
        type: 'error',
        message: 'Failed to process correction. Please try again.',
        section: 'System Error'
      });
    }
  };

  const getConfidenceColor = (confidence) => {
    switch (confidence) {
      case 'high': return 'confidence-high';
      case 'medium': return 'confidence-medium';
      case 'low': return 'confidence-low';
      default: return '';
    }
  };

  const getConfidenceHexColor = (confidence) => {
    switch (confidence) {
      case 'high': return '#10b981';
      case 'medium': return '#f59e0b';
      case 'low': return '#ef4444';
      default: return '#6b7280';
    }
  };

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white shadow-sm border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center h-16">
            <div className="flex items-center space-x-3">
              <Bot className="w-8 h-8 text-primary-600" />
              <div>
                <h1 className="text-xl font-semibold text-gray-900">
                  Agentic AI Form Verification
                </h1>
                <p className="text-sm text-gray-500">
                  Intelligent Financial Form Processing
                </p>
              </div>
            </div>
            
            <div className="flex items-center space-x-4">
              <label className="cursor-pointer bg-primary-600 hover:bg-primary-700 text-white px-4 py-2 rounded-lg flex items-center space-x-2 transition-colors">
                <Upload className="w-4 h-4" />
                <span>Upload PDF</span>
                <input
                  type="file"
                  accept=".pdf"
                  onChange={handleFileUpload}
                  className="hidden"
                  disabled={isLoading}
                />
              </label>
            </div>
          </div>
        </div>
      </header>

      {/* Agent Message */}
      {agentMessage && (
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 mt-4">
          <AgentMessage
            message={agentMessage}
            onDismiss={() => setAgentMessage(null)}
          />
        </div>
      )}

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
        {isLoading ? (
          <div className="flex justify-center items-center h-64">
            <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600"></div>
          </div>
        ) : documentData ? (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Left Panel - Document Viewer */}
            <div className="document-viewer p-6">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-lg font-semibold text-gray-900 flex items-center space-x-2">
                  <FileText className="w-5 h-5" />
                  <span>Document Viewer</span>
                </h2>
                <span className="text-sm text-gray-500">
                  {documentData.image_urls.length} pages
                </span>
              </div>
              
              <DocumentViewer
                imageUrls={documentData.image_urls}
                boundingBoxes={documentData.bounding_boxes}
                selectedSection={selectedSection}
                onBoundingBoxClick={handleBoundingBoxClick}
              />
            </div>

            {/* Right Panel - Form */}
            <div className="form-panel p-6">
              <h2 className="text-lg font-semibold text-gray-900 mb-4">
                Extracted Information
              </h2>
              
              <FormPanel
                formData={formData}
                confidenceMap={confidenceMap}
                selectedSection={selectedSection}
                onFieldChange={handleFieldChange}
                getConfidenceColor={getConfidenceColor}
                getConfidenceHexColor={getConfidenceHexColor}
              />
            </div>
          </div>
        ) : (
          <div className="text-center py-12">
            <FileText className="w-16 h-16 text-gray-400 mx-auto mb-4" />
            <h3 className="text-lg font-medium text-gray-900 mb-2">
              No Document Loaded
            </h3>
            <p className="text-gray-500 mb-4">
              Upload a PDF to begin the verification process
            </p>
            <label className="cursor-pointer bg-primary-600 hover:bg-primary-700 text-white px-6 py-3 rounded-lg inline-flex items-center space-x-2 transition-colors">
              <Upload className="w-5 h-5" />
              <span>Upload PDF</span>
              <input
                type="file"
                accept=".pdf"
                onChange={handleFileUpload}
                className="hidden"
                disabled={isLoading}
              />
            </label>
          </div>
        )}
      </main>
    </div>
  );
}

export default App;
