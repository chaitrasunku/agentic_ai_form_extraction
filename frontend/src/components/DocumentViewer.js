import React, { useState } from 'react';
import { ZoomIn, ZoomOut, ChevronLeft, ChevronRight, Maximize2 } from 'lucide-react';

const DocumentViewer = ({
  imageUrls,
  boundingBoxes,
  selectedSection,
  onBoundingBoxClick,
  onImageClick
}) => {
  const [currentPage, setCurrentPage] = useState(0);
  const [zoomLevel, setZoomLevel] = useState(1);
  const [imageSize, setImageSize] = useState({ width: 0, height: 0 });

  const handleImageLoad = (event) => {
    const { naturalWidth, naturalHeight } = event.target;
    setImageSize({ width: naturalWidth, height: naturalHeight });
  };

  const handleZoomIn = () => {
    setZoomLevel(prev => Math.min(prev + 0.25, 3));
  };

  const handleZoomOut = () => {
    setZoomLevel(prev => Math.max(prev - 0.25, 0.5));
  };

  const handleResetZoom = () => {
    setZoomLevel(1);
  };

  const handlePreviousPage = () => {
    setCurrentPage(prev => Math.max(prev - 1, 0));
  };

  const handleNextPage = () => {
    setCurrentPage(prev => Math.min(prev + 1, imageUrls.length - 1));
  };

  const handleImageClick = (event) => {
    if (!onImageClick) return;

    const rect = event.target.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;

    // Scale coordinates to original image size
    const scaleX = imageSize.width / rect.width;
    const scaleY = imageSize.height / rect.height;

    const originalX = Math.round(x * scaleX);
    const originalY = Math.round(y * scaleY);

    onImageClick(originalX, originalY, currentPage + 1);
  };

  const handleBoundingBoxClick = (box, event) => {
    event.stopPropagation();
    onBoundingBoxClick(box.section);
  };

  const scaleBoundingBox = (box) => {
    const containerWidth = 600; // Fixed container width
    const containerHeight = 800; // Fixed container height
    const scaleX = containerWidth / imageSize.width;
    const scaleY = containerHeight / imageSize.height;

    return {
      x: box.x * scaleX,
      y: box.y * scaleY,
      width: box.width * scaleX,
      height: box.height * scaleY
    };
  };

  const currentPageBoxes = boundingBoxes.filter(box => box.page === currentPage + 1);

  return (
    <div className="space-y-4">
      {/* Controls */}
      <div className="flex items-center justify-between bg-gray-50 p-3 rounded-lg">
        <div className="flex items-center space-x-2">
          <button
            onClick={handleZoomOut}
            className="p-2 hover:bg-gray-200 rounded-lg transition-colors"
            title="Zoom Out"
          >
            <ZoomOut className="w-4 h-4" />
          </button>
          <span className="text-sm font-medium text-gray-700 min-w-[60px] text-center">
            {Math.round(zoomLevel * 100)}%
          </span>
          <button
            onClick={handleZoomIn}
            className="p-2 hover:bg-gray-200 rounded-lg transition-colors"
            title="Zoom In"
          >
            <ZoomIn className="w-4 h-4" />
          </button>
          <button
            onClick={handleResetZoom}
            className="p-2 hover:bg-gray-200 rounded-lg transition-colors"
            title="Reset Zoom"
          >
            <Maximize2 className="w-4 h-4" />
          </button>
        </div>

        {imageUrls.length > 1 && (
          <div className="flex items-center space-x-2">
            <button
              onClick={handlePreviousPage}
              disabled={currentPage === 0}
              className="p-2 hover:bg-gray-200 rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              title="Previous Page"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span className="text-sm font-medium text-gray-700 min-w-[80px] text-center">
              Page {currentPage + 1} of {imageUrls.length}
            </span>
            <button
              onClick={handleNextPage}
              disabled={currentPage === imageUrls.length - 1}
              className="p-2 hover:bg-gray-200 rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              title="Next Page"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        )}
      </div>

      {/* Document Container */}
      <div className="relative bg-gray-100 rounded-lg overflow-hidden" style={{ height: '800px' }}>
        <div
          className="w-full h-full flex items-center justify-center overflow-auto"
          style={{
            transform: `scale(${zoomLevel})`,
            transformOrigin: 'center center'
          }}
        >
          <div className="relative">
            <img
              src={imageUrls[currentPage]}
              alt={`Document page ${currentPage + 1}`}
              className="max-w-full max-h-full object-contain cursor-crosshair"
              onLoad={handleImageLoad}
              onClick={handleImageClick}
              style={{ width: '600px', height: '800px' }}
            />

            {/* Bounding Boxes */}
            {imageSize.width > 0 && currentPageBoxes.map((box, index) => {
              const scaledBox = scaleBoundingBox(box);
              const isActive = selectedSection === box.section;

              return (
                <div
                  key={index}
                  className={`bounding-box ${isActive ? 'active' : ''}`}
                  style={{
                    position: 'absolute',
                    left: `${scaledBox.x}px`,
                    top: `${scaledBox.y}px`,
                    width: `${scaledBox.width}px`,
                    height: `${scaledBox.height}px`,
                  }}
                  onClick={(e) => handleBoundingBoxClick(box, e)}
                  title={box.section}
                >
                  <div className="absolute top-0 left-0 bg-blue-600 text-white text-xs px-2 py-1 rounded-br-lg">
                    {box.section}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Section Legend */}
      <div className="bg-gray-50 p-3 rounded-lg">
        <h4 className="text-sm font-medium text-gray-700 mb-2">Form Sections:</h4>
        <div className="grid grid-cols-2 gap-2 text-xs">
          {boundingBoxes.map((box, index) => {
            const isActive = selectedSection === box.section;
            return (
              <div
                key={index}
                className={`flex items-center space-x-2 p-2 rounded cursor-pointer transition-colors ${isActive ? 'bg-blue-100 text-blue-700' : 'hover:bg-gray-100'
                  }`}
                onClick={() => onBoundingBoxClick(box.section)}
              >
                <div className={`w-3 h-3 rounded-full ${isActive ? 'bg-blue-600' : 'bg-gray-400'
                  }`}></div>
                <span>{box.section}</span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};

export default DocumentViewer;
