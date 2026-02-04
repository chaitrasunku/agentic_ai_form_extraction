import React, { useState, useEffect } from 'react';
import DocumentViewer from './components/DocumentViewer';
import FormPanel from './components/FormPanel';
import AgentMessage from './components/AgentMessage';
import { Upload, FileText, Bot } from 'lucide-react';
import axios from 'axios';

const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:8001';

function App() {
  const [documentData, setDocumentData] = useState(null);
  const [selectedSection, setSelectedSection] = useState(null);
  const [agentMessage, setAgentMessage] = useState(null);
  const [formData, setFormData] = useState({});
  const [confidenceMap, setConfidenceMap] = useState({});
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    // System ready message - no auto-loading of sample documents
    setAgentMessage({
      type: 'info',
      message: 'Backend AI is ready. Please upload a PDF to begin real OCR processing.',
      section: 'System Ready'
    });
  }, []);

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

      // Backend processes PDF with real OCR and agentic logic
      const response = await axios.post(`${API_BASE_URL}/uploadDocument`, formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });

      setDocumentData(response.data);
      setSelectedSection(null);

      // Convert backend response to simple format
      const simpleFormData = {};
      const simpleConfidenceMap = {};

      // Convert image URLs to full URLs
      const fullImageUrls = response.data.image_urls.map(url =>
        url.startsWith('/api/') ? `${API_BASE_URL}${url}` : url
      );

      Object.entries(response.data.extracted_data).forEach(([key, field]) => {
        simpleFormData[key] = field.value;
        simpleConfidenceMap[key] = field.confidence;
      });

      setFormData(simpleFormData);
      setConfidenceMap(simpleConfidenceMap);

      setDocumentData({
        ...response.data,
        image_urls: fullImageUrls
      });

      setAgentMessage({
        type: 'success',
        message: `Backend AI processed ${response.data.processing_summary.pages_processed} pages. Extracted ${response.data.processing_summary.total_fields_extracted} fields using real OCR.`,
        section: 'Backend AI Processing'
      });

    } catch (error) {
      console.error('Error uploading document:', error);
      setAgentMessage({
        type: 'error',
        message: 'Backend AI processing failed. Please check the file and try again.',
        section: 'Upload Error'
      });
    } finally {
      setIsLoading(false);
    }
  };

  const handleBoundingBoxClick = async (section) => {
    setSelectedSection(section);

    try {
      // Backend handles section intelligence
      const response = await axios.get(`${API_BASE_URL}/getBoundingBoxInfo/${encodeURIComponent(section)}`);

      setAgentMessage({
        type: 'info',
        message: `Backend AI identified section: ${section}. Related fields: ${response.data.related_fields.join(', ')}`,
        section: section
      });
    } catch (error) {
      console.error('Error getting bounding box info:', error);
    }
  };

  const handleFieldChange = async (fieldName, oldValue, newValue) => {
    if (oldValue === newValue) return;

    try {
      // Backend agentic learning from correction
      const response = await axios.post(`${API_BASE_URL}/learnCorrection`, {
        document_id: documentData.document_id,
        field_name: fieldName,
        old_value: oldValue,
        new_value: newValue,
        folio_number: formData.folio_number
      });

      // Update form data with backend's intelligent response
      const updatedFormData = { ...formData };
      response.data.updated_fields.forEach(field => {
        updatedFormData[field.name] = field.value;
      });
      setFormData(updatedFormData);

      // Update confidence scores from backend
      setConfidenceMap(prev => ({
        ...prev,
        ...response.data.confidence_map
      }));

      // Show backend's agentic message
      setAgentMessage({
        type: response.data.agent_action === 'validation_error' ? 'warning' : 'success',
        message: response.data.message_to_user,
        section: response.data.section
      });

      // Show impact analysis if available
      if (response.data.impact_analysis) {
        console.log('Backend AI Impact Analysis:', response.data.impact_analysis);
      }

    } catch (error) {
      console.error('Error in backend learning:', error);
      setAgentMessage({
        type: 'error',
        message: 'Backend AI learning failed. Please try again.',
        section: 'System Error'
      });
    }
  };

  const handleImageClick = async (x, y, page) => {
    try {
      // Backend processes click coordinates intelligently
      const response = await axios.post(`${API_BASE_URL}/processClick`, {
        x: x,
        y: y,
        page: page
      });

      if (response.data.clicked_section) {
        setSelectedSection(response.data.clicked_section);

        setAgentMessage({
          type: 'info',
          message: `Backend AI detected click on: ${response.data.clicked_section}`,
          section: 'Click Intelligence'
        });
      }

    } catch (error) {
      console.error('Error processing click:', error);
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
                  Backend AI Form Verification
                </h1>
                <p className="text-sm text-gray-500">
                  Real OCR & Agentic Processing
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
            <div className="text-center">
              <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600 mx-auto mb-4"></div>
              <p className="text-gray-600">Backend AI is processing your document...</p>
            </div>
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
                <div className="text-sm text-gray-500">
                  <span>Backend AI: {documentData.processing_summary.total_fields_extracted} fields extracted</span>
                </div>
              </div>

              <DocumentViewer
                imageUrls={documentData.image_urls}
                boundingBoxes={documentData.bounding_boxes}
                selectedSection={selectedSection}
                onBoundingBoxClick={handleBoundingBoxClick}
                onImageClick={handleImageClick}
              />
            </div>

            {/* Right Panel - Form */}
            <div className="form-panel p-6">
              <h2 className="text-lg font-semibold text-gray-900 mb-4">
                Backend AI Extracted Data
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
              Backend AI Ready
            </h3>
            <p className="text-gray-500 mb-4">
              Upload a PDF for real OCR extraction and agentic processing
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
