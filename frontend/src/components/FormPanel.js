import React, { useState } from 'react';
import { CheckCircle, AlertCircle, XCircle, Info } from 'lucide-react';

const FormPanel = ({
  formData,
  confidenceMap,
  selectedSection,
  onFieldChange,
  getConfidenceColor,
  getConfidenceHexColor
}) => {
  const [focusedField, setFocusedField] = useState(null);

  // Field label mapping for better display
  const fieldLabels = {
    'first_account_holder': 'First Account Holder',
    'second_account_holder': 'Second Account Holder',
    'third_account_holder': 'Third Account Holder',
    'guardian_name': 'Guardian Name',
    'investor_name': 'Investor Name',
    'folio_number': 'Folio Number',
    'pan': 'PAN',
    'kyc_status': 'KYC Status',
    'scheme': 'Scheme',
    'units': 'Units',
    'amount': 'Amount (₹)',
    'bank_account': 'Bank Account',
    'bank_ifsc': 'Bank IFSC'
  };

  // Field type mapping
  const fieldTypes = {
    'units': 'number',
    'amount': 'number',
    'folio_number': 'text',
    'pan': 'text',
    'bank_account': 'text',
    'bank_ifsc': 'text'
  };

  // Field placeholder mapping
  const fieldPlaceholders = {
    'first_account_holder': 'Enter first account holder name',
    'second_account_holder': 'Enter second account holder name',
    'third_account_holder': 'Enter third account holder name',
    'guardian_name': 'Enter guardian name',
    'investor_name': 'Enter investor full name',
    'folio_number': 'Enter folio number',
    'pan': 'Enter PAN number',
    'kyc_status': 'KYC status',
    'scheme': 'Enter scheme name',
    'units': 'Enter number of units',
    'amount': 'Enter redemption amount',
    'bank_account': 'Enter bank account number',
    'bank_ifsc': 'Enter IFSC code'
  };

  const handleFieldBlur = (fieldName, value) => {
    if (focusedField && formData[fieldName] !== value) {
      onFieldChange(fieldName, formData[fieldName], value);
    }
    setFocusedField(null);
  };

  const handleFieldFocus = (fieldName) => {
    setFocusedField(fieldName);
  };

  const getConfidenceIcon = (confidence) => {
    switch (confidence) {
      case 'high':
        return <CheckCircle className="w-4 h-4" style={{ color: getConfidenceHexColor(confidence) }} />;
      case 'medium':
        return <AlertCircle className="w-4 h-4" style={{ color: getConfidenceHexColor(confidence) }} />;
      case 'low':
        return <XCircle className="w-4 h-4" style={{ color: getConfidenceHexColor(confidence) }} />;
      default:
        return <Info className="w-4 h-4 text-gray-400" />;
    }
  };

  const getConfidenceExplanation = (fieldName, confidence) => {
    const explanations = {
      high: "Verified through database match or user correction",
      medium: "Likely correct based on OCR extraction",
      low: "Uncertain extraction - please verify"
    };
    return explanations[confidence] || "Confidence level not determined";
  };

  const isFieldInSelectedSection = (fieldName) => {
    if (!selectedSection) return false;

    const sectionFieldMap = {
      'Investor Details': ['first_account_holder', 'second_account_holder', 'third_account_holder', 'guardian_name', 'investor_name', 'pan', 'kyc_status'],
      'Folio & PAN': ['folio_number', 'pan'],
      'Redemption Details': ['units', 'amount', 'scheme'],
      'Bank Details': ['bank_account', 'bank_ifsc']
    };

    return sectionFieldMap[selectedSection]?.includes(fieldName) || false;
  };

  const renderFormField = (fieldName) => {
    const confidence = confidenceMap[fieldName] || 'medium';
    const isInSelectedSection = isFieldInSelectedSection(fieldName);
    const value = formData[fieldName] || '';
    const label = fieldLabels[fieldName] || fieldName.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
    const type = fieldTypes[fieldName] || 'text';
    const placeholder = fieldPlaceholders[fieldName] || `Enter ${label.toLowerCase()}`;

    return (
      <div
        key={fieldName}
        className={`space-y-2 p-4 rounded-lg border transition-all ${getConfidenceColor(confidence)
          } ${isInSelectedSection
            ? 'ring-2 ring-blue-500 ring-opacity-50 bg-blue-50'
            : 'bg-white'
          }`}
      >
        <div className="flex items-center justify-between">
          <label className="block text-sm font-medium text-gray-700">
            {label}
          </label>
          <div className="flex items-center space-x-2">
            {getConfidenceIcon(confidence)}
            <span
              className="text-xs font-medium capitalize"
              style={{ color: getConfidenceHexColor(confidence) }}
            >
              {confidence} confidence
            </span>
          </div>
        </div>

        <input
          type={type}
          value={value}
          onChange={(e) => {
            // Update local state for immediate feedback
            const updatedData = { ...formData };
            updatedData[fieldName] = type === 'number'
              ? parseFloat(e.target.value) || 0
              : e.target.value;
            // This will be handled by onBlur for the API call
          }}
          onBlur={(e) => handleFieldBlur(fieldName, e.target.value)}
          onFocus={() => handleFieldFocus(fieldName)}
          placeholder={placeholder}
          className={`w-full px-3 py-2 border rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 ${isInSelectedSection
              ? 'border-blue-300 bg-blue-50'
              : 'border-gray-300'
            }`}
        />

        <div className="flex items-start space-x-2 text-xs text-gray-600">
          <Info className="w-3 h-3 mt-0.5 flex-shrink-0" />
          <span>{getConfidenceExplanation(fieldName, confidence)}</span>
        </div>

        {isInSelectedSection && (
          <div className="text-xs text-blue-600 font-medium">
            ✓ Selected from {selectedSection}
          </div>
        )}
      </div>
    );
  };

  return (
    <div className="space-y-4">
      {/* Selected Section Indicator */}
      {selectedSection && (
        <div className="bg-blue-50 border border-blue-200 rounded-lg p-3">
          <div className="flex items-center space-x-2">
            <div className="w-3 h-3 bg-blue-600 rounded-full"></div>
            <span className="text-sm font-medium text-blue-800">
              Currently viewing: {selectedSection}
            </span>
          </div>
        </div>
      )}

      {/* Form Fields - Dynamic Rendering */}
      <div className="space-y-4">
        {Object.keys(formData).length > 0 ? (
          Object.keys(formData).map(fieldName => renderFormField(fieldName))
        ) : (
          <div className="text-center py-8 text-gray-500">
            <p>No fields extracted yet. Please upload a document.</p>
          </div>
        )}
      </div>

      {/* Confidence Legend */}
      <div className="bg-gray-50 rounded-lg p-4">
        <h4 className="text-sm font-medium text-gray-700 mb-3">Confidence Levels:</h4>
        <div className="space-y-2">
          <div className="flex items-center space-x-3">
            <CheckCircle className="w-4 h-4 text-green-500" />
            <span className="text-sm text-gray-600">
              <strong>High:</strong> Verified through database or user correction
            </span>
          </div>
          <div className="flex items-center space-x-3">
            <AlertCircle className="w-4 h-4 text-amber-500" />
            <span className="text-sm text-gray-600">
              <strong>Medium:</strong> Likely correct based on OCR extraction
            </span>
          </div>
          <div className="flex items-center space-x-3">
            <XCircle className="w-4 h-4 text-red-500" />
            <span className="text-sm text-gray-600">
              <strong>Low:</strong> Uncertain extraction - please verify
            </span>
          </div>
        </div>
      </div>

      {/* Instructions */}
      <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
        <h4 className="text-sm font-medium text-blue-800 mb-2">How to Use:</h4>
        <ul className="text-sm text-blue-700 space-y-1">
          <li>• Click on sections in the document viewer to highlight related fields</li>
          <li>• Edit any field to trigger intelligent re-validation</li>
          <li>• Confidence scores update automatically based on corrections</li>
          <li>• The system learns from your corrections to improve accuracy</li>
        </ul>
      </div>
    </div>
  );
};

export default FormPanel;
