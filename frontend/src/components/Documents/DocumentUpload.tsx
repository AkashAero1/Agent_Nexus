import { useState, useRef, useCallback } from 'react';
import { Upload, File, FileText, X, Loader2, CheckCircle } from 'lucide-react';
import { uploadDocument } from '../../services/documents';

interface Props {
  onUploadComplete: () => void;
}

export default function DocumentUpload({ onUploadComplete }: Props) {
  const [dragOver, setDragOver] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [success, setSuccess] = useState(false);
  const [error, setError] = useState('');
  const fileInputRef = useRef<HTMLInputElement>(null);

  const acceptedTypes = ['.pdf', '.docx', '.txt', '.md'];

  const getFileIcon = (name: string) => {
    const ext = name.split('.').pop()?.toLowerCase();
    if (ext === 'pdf') return <FileText className="w-5 h-5 text-red-400" />;
    if (ext === 'docx') return <FileText className="w-5 h-5 text-blue-400" />;
    if (ext === 'md') return <FileText className="w-5 h-5 text-purple-400" />;
    return <File className="w-5 h-5 text-[#8b8d93]" />;
  };

  const formatSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const validateFile = (file: File): boolean => {
    const ext = '.' + file.name.split('.').pop()?.toLowerCase();
    if (!acceptedTypes.includes(ext)) {
      setError(`Unsupported file type. Accepted: ${acceptedTypes.join(', ')}`);
      return false;
    }
    if (file.size > 50 * 1024 * 1024) {
      setError('File size must be less than 50MB');
      return false;
    }
    return true;
  };

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files[0];
    if (file && validateFile(file)) {
      setSelectedFile(file);
      setError('');
      setSuccess(false);
    }
  }, []);

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file && validateFile(file)) {
      setSelectedFile(file);
      setError('');
      setSuccess(false);
    }
  };

  const handleUpload = async () => {
    if (!selectedFile) return;
    setUploading(true);
    setProgress(0);
    setError('');

    try {
      // Simulate progress
      const interval = setInterval(() => {
        setProgress((p) => Math.min(p + 10, 90));
      }, 200);

      await uploadDocument(selectedFile, {});
      clearInterval(interval);
      setProgress(100);
      setSuccess(true);
      setSelectedFile(null);
      onUploadComplete();

      setTimeout(() => {
        setSuccess(false);
        setProgress(0);
      }, 3000);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Upload failed');
      setProgress(0);
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="bg-[#1a1b26] rounded-xl border border-[#2a2b36] p-6">
      {/* Drop zone */}
      <div
        onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
        onDragLeave={() => setDragOver(false)}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
        className={`border-2 border-dashed rounded-lg p-8 text-center cursor-pointer transition-all duration-200 ${
          dragOver
            ? 'border-blue-500 bg-blue-500/5'
            : 'border-[#2a2b36] hover:border-[#3a3b46] hover:bg-[#0f1117]/50'
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept={acceptedTypes.join(',')}
          onChange={handleFileSelect}
          className="hidden"
        />
        <Upload className={`w-8 h-8 mx-auto mb-3 ${dragOver ? 'text-blue-400' : 'text-[#8b8d93]'}`} />
        <p className="text-[#e1e2e6] font-medium">
          Drop files here or <span className="text-blue-400">browse</span>
        </p>
        <p className="text-[#8b8d93] text-sm mt-1">
          Supports PDF, DOCX, TXT, and Markdown (max 50MB)
        </p>
      </div>

      {/* Selected file */}
      {selectedFile && (
        <div className="mt-4 flex items-center gap-3 p-3 bg-[#0f1117] rounded-lg">
          {getFileIcon(selectedFile.name)}
          <div className="flex-1 min-w-0">
            <p className="text-sm text-white truncate">{selectedFile.name}</p>
            <p className="text-xs text-[#8b8d93]">{formatSize(selectedFile.size)}</p>
          </div>
          {!uploading && (
            <button
              onClick={(e) => { e.stopPropagation(); setSelectedFile(null); }}
              className="p-1 hover:bg-[#2a2b36] rounded transition-colors"
            >
              <X className="w-4 h-4 text-[#8b8d93]" />
            </button>
          )}
        </div>
      )}

      {/* Progress bar */}
      {(uploading || success) && (
        <div className="mt-3">
          <div className="h-2 bg-[#0f1117] rounded-full overflow-hidden">
            <div
              className={`h-full rounded-full transition-all duration-300 ${
                success ? 'bg-green-500' : 'bg-blue-500'
              }`}
              style={{ width: `${progress}%` }}
            />
          </div>
        </div>
      )}

      {/* Success message */}
      {success && (
        <div className="mt-3 flex items-center gap-2 text-green-400 text-sm">
          <CheckCircle className="w-4 h-4" />
          Document uploaded successfully
        </div>
      )}

      {/* Error */}
      {error && (
        <p className="mt-3 text-red-400 text-sm">{error}</p>
      )}

      {/* Upload button */}
      {selectedFile && !uploading && !success && (
        <button
          onClick={handleUpload}
          className="mt-4 px-6 py-2 bg-blue-500 text-white rounded-lg hover:bg-blue-600 transition-colors flex items-center gap-2"
        >
          <Upload className="w-4 h-4" />
          Upload Document
        </button>
      )}

      {uploading && (
        <div className="mt-3 flex items-center gap-2 text-blue-400 text-sm">
          <Loader2 className="w-4 h-4 animate-spin" />
          Uploading...
        </div>
      )}
    </div>
  );
}
