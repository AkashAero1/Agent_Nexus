import { useState } from 'react';
import { FileText, File, Trash2, AlertCircle, FolderOpen } from 'lucide-react';
import { deleteDocument } from '../../services/documents';
import type { Document } from '../../types';

interface Props {
  documents: Document[];
  onDelete: () => void;
}

export default function DocumentList({ documents, onDelete }: Props) {
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [confirmId, setConfirmId] = useState<string | null>(null);

  const getFileIcon = (filename: string) => {
    const ext = filename.split('.').pop()?.toLowerCase();
    if (ext === 'pdf') return <FileText className="w-4 h-4 text-red-400" />;
    if (ext === 'docx') return <FileText className="w-4 h-4 text-blue-400" />;
    if (ext === 'md') return <FileText className="w-4 h-4 text-purple-400" />;
    return <File className="w-4 h-4 text-[#8b8d93]" />;
  };

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'ready':
        return <span className="px-2 py-0.5 text-xs rounded-full bg-green-500/10 text-green-400">Ready</span>;
      case 'processing':
        return <span className="px-2 py-0.5 text-xs rounded-full bg-yellow-500/10 text-yellow-400">Processing</span>;
      case 'error':
        return <span className="px-2 py-0.5 text-xs rounded-full bg-red-500/10 text-red-400">Error</span>;
      default:
        return <span className="px-2 py-0.5 text-xs rounded-full bg-[#2a2b36] text-[#8b8d93]">{status}</span>;
    }
  };

  const formatSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const formatDate = (dateStr: string) => {
    return new Date(dateStr).toLocaleDateString('en-US', {
      month: 'short', day: 'numeric', year: 'numeric',
    });
  };

  const handleDelete = async (id: string) => {
    if (confirmId !== id) {
      setConfirmId(id);
      return;
    }
    setDeletingId(id);
    try {
      await deleteDocument(id);
      onDelete();
    } catch (err) {
      console.error('Failed to delete:', err);
    } finally {
      setDeletingId(null);
      setConfirmId(null);
    }
  };

  if (documents.length === 0) {
    return (
      <div className="bg-[#1a1b26] rounded-xl border border-[#2a2b36] p-12 text-center">
        <FolderOpen className="w-12 h-12 mx-auto text-[#8b8d93] opacity-30 mb-3" />
        <p className="text-[#e1e2e6] font-medium">No documents found</p>
        <p className="text-sm text-[#8b8d93] mt-1">Upload documents to build your knowledge base</p>
      </div>
    );
  }

  return (
    <div className="bg-[#1a1b26] rounded-xl border border-[#2a2b36] overflow-hidden">
      <table className="w-full">
        <thead>
          <tr className="border-b border-[#2a2b36]">
            <th className="text-left text-xs font-medium text-[#8b8d93] uppercase tracking-wider px-4 py-3">Name</th>
            <th className="text-left text-xs font-medium text-[#8b8d93] uppercase tracking-wider px-4 py-3">Size</th>
            <th className="text-left text-xs font-medium text-[#8b8d93] uppercase tracking-wider px-4 py-3">Chunks</th>
            <th className="text-left text-xs font-medium text-[#8b8d93] uppercase tracking-wider px-4 py-3">Status</th>
            <th className="text-left text-xs font-medium text-[#8b8d93] uppercase tracking-wider px-4 py-3">Date</th>
            <th className="text-right text-xs font-medium text-[#8b8d93] uppercase tracking-wider px-4 py-3">Actions</th>
          </tr>
        </thead>
        <tbody>
          {documents.map((doc) => (
            <tr
              key={doc.id}
              className="border-b border-[#2a2b36] last:border-0 hover:bg-[#0f1117]/50 transition-colors"
            >
              <td className="px-4 py-3">
                <div className="flex items-center gap-2">
                  {getFileIcon(doc.filename)}
                  <span className="text-sm text-white truncate max-w-xs">{doc.filename}</span>
                </div>
              </td>
              <td className="px-4 py-3 text-sm text-[#8b8d93]">{formatSize(doc.file_size_bytes)}</td>
              <td className="px-4 py-3 text-sm text-[#8b8d93]">{doc.chunk_count}</td>
              <td className="px-4 py-3">{getStatusBadge(doc.status)}</td>
              <td className="px-4 py-3 text-sm text-[#8b8d93]">{formatDate(doc.created_at)}</td>
              <td className="px-4 py-3 text-right">
                <button
                  onClick={() => handleDelete(doc.id)}
                  disabled={deletingId === doc.id}
                  className={`p-1.5 rounded-lg transition-colors ${
                    confirmId === doc.id
                      ? 'bg-red-500/20 text-red-400'
                      : 'hover:bg-[#2a2b36] text-[#8b8d93] hover:text-red-400'
                  }`}
                  title={confirmId === doc.id ? 'Click again to confirm' : 'Delete'}
                >
                  {deletingId === doc.id ? (
                    <AlertCircle className="w-4 h-4 animate-pulse" />
                  ) : (
                    <Trash2 className="w-4 h-4" />
                  )}
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
