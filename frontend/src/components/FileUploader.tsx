import React, { useState, useRef } from 'react'
import { apiFetch } from '../lib/api'

interface FileUploaderProps {
  subjectId: string
  sourceType: 'syllabus' | 'textbook' | 'notes' | 'pyq'
  label: string
  description: string
  onUploaded: () => void
}

export default function FileUploader({
  subjectId,
  sourceType,
  label,
  description,
  onUploaded,
}: FileUploaderProps) {
  const [uploading, setUploading] = useState(false)
  const [progress, setProgress] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const [paperYear, setPaperYear] = useState<number | ''>(new Date().getFullYear())
  const fileInputRef = useRef<HTMLInputElement>(null)

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return

    setError(null)
    setUploading(true)
    setProgress(0)

    try {
      const mimeType = file.type || (file.name.endsWith('.txt') ? 'text/plain' : 'application/pdf')

      // 1. Request presigned URL from FastAPI backend
      const presign = await apiFetch<{
        upload_url: string
        s3_key: string
        file_id: string
      }>(`/subjects/${subjectId}/files/presign`, {
        method: 'POST',
        body: JSON.stringify({
          file_name: file.name,
          mime_type: mimeType,
          size_bytes: file.size,
          source_type: sourceType,
          paper_year: sourceType === 'pyq' && paperYear ? Number(paperYear) : null,
        }),
      })

      // 2. Direct browser upload to S3 using XMLHttpRequest for progress
      await new Promise<void>((resolve, reject) => {
        const xhr = new XMLHttpRequest()
        xhr.open('PUT', presign.upload_url, true)
        xhr.setRequestHeader('Content-Type', mimeType)

        xhr.upload.onprogress = (evt) => {
          if (evt.lengthComputable) {
            setProgress(Math.round((evt.loaded / evt.total) * 100))
          }
        }

        xhr.onload = () => {
          if (xhr.status >= 200 && xhr.status < 300) {
            resolve()
          } else {
            reject(new Error(`S3 upload failed (status ${xhr.status})`))
          }
        }

        xhr.onerror = () =>
          reject(
            new Error(
              'S3 upload blocked (CORS / Network error). Ensure your AWS S3 bucket has CORS enabled for http://localhost:5173.'
            )
          )
        xhr.send(file)
      })

      // 3. Confirm upload with FastAPI backend
      await apiFetch(`/subjects/${subjectId}/files/confirm`, {
        method: 'POST',
        body: JSON.stringify({ file_id: presign.file_id }),
      })

      onUploaded()
      if (fileInputRef.current) fileInputRef.current.value = ''
    } catch (err: any) {
      setError(err.message || 'Upload failed')
    } finally {
      setUploading(false)
    }
  }

  return (
    <div className="border border-dashed border-gray-300 rounded-lg p-4 bg-gray-50 flex flex-col justify-between">
      <div>
        <h4 className="font-semibold text-gray-800 text-sm">{label}</h4>
        <p className="text-xs text-gray-500 mt-0.5">{description}</p>
        {sourceType === 'pyq' && (
          <div className="mt-2">
            <label className="text-xs text-gray-600 block mb-1">Paper Year:</label>
            <input
              type="number"
              value={paperYear}
              onChange={(e) => setPaperYear(e.target.value === '' ? '' : parseInt(e.target.value, 10))}
              placeholder="e.g. 2024"
              className="w-24 text-xs border rounded px-2 py-1 bg-white"
            />
          </div>
        )}
      </div>

      <div className="mt-3">
        {error && <p className="text-xs text-red-600 mb-2">{error}</p>}
        {uploading ? (
          <div>
            <div className="flex justify-between text-xs text-gray-600 mb-1">
              <span>Uploading to S3...</span>
              <span>{progress}%</span>
            </div>
            <div className="w-full bg-gray-200 rounded-full h-1.5 overflow-hidden">
              <div className="bg-blue-600 h-1.5 rounded-full" style={{ width: `${progress}%` }} />
            </div>
          </div>
        ) : (
          <div>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.txt"
              onChange={handleUpload}
              className="hidden"
              id={`upload-${sourceType}`}
            />
            <label
              htmlFor={`upload-${sourceType}`}
              className="cursor-pointer inline-flex items-center justify-center w-full px-3 py-1.5 border border-gray-300 shadow-sm text-xs font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
            >
              Select PDF or TXT
            </label>
          </div>
        )}
      </div>
    </div>
  )
}
