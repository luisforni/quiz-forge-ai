"use client";

import { useEffect, useRef, useState } from "react";
import { Trash2, Upload, Plus, FileText } from "lucide-react";
import { cn } from "@/lib/utils";
import { createTopic, deleteTopic, getTopics, uploadDocument, type Topic } from "@/lib/api";
import { useLanguage } from "@/context/language";

export default function KnowledgePage() {
  const { t } = useLanguage();
  const [topics, setTopics] = useState<Topic[]>([]);
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [creating, setCreating] = useState(false);
  const [uploadingId, setUploadingId] = useState<string | null>(null);
  const [uploadMsg, setUploadMsg] = useState<Record<string, string>>({});
  const fileRefs = useRef<Record<string, HTMLInputElement | null>>({});

  useEffect(() => {
    getTopics().then(setTopics);
  }, []);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!newName.trim()) return;
    setCreating(true);
    const topic = await createTopic(newName.trim(), newDesc.trim());
    setTopics((prev) => [topic, ...prev]);
    setNewName("");
    setNewDesc("");
    setCreating(false);
  }

  async function handleDelete(id: string) {
    await deleteTopic(id);
    setTopics((prev) => prev.filter((topic) => topic.id !== id));
  }

  async function handleUpload(topicId: string, file: File) {
    setUploadingId(topicId);
    try {
      const res = await uploadDocument(topicId, file);
      setUploadMsg((prev) => ({ ...prev, [topicId]: `Indexed ${res.indexed_chunks} chunks` }));
    } catch {
      setUploadMsg((prev) => ({ ...prev, [topicId]: "Upload failed" }));
    } finally {
      setUploadingId(null);
      setTimeout(() => setUploadMsg((prev) => ({ ...prev, [topicId]: "" })), 3000);
    }
  }

  return (
    <div className="flex flex-col gap-8">
      <h1 className="text-3xl font-bold">{t("knowledge.title")}</h1>

      <form onSubmit={handleCreate} className="flex flex-col gap-3 rounded-xl border border-gray-700 p-6">
        <h2 className="font-semibold text-lg">{t("knowledge.new")}</h2>
        <input
          className="rounded-lg bg-gray-800 border border-gray-600 px-4 py-2 text-sm outline-none focus:border-blue-500"
          placeholder={t("knowledge.name.placeholder")}
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
          required
        />
        <input
          className="rounded-lg bg-gray-800 border border-gray-600 px-4 py-2 text-sm outline-none focus:border-blue-500"
          placeholder={t("knowledge.desc.placeholder")}
          value={newDesc}
          onChange={(e) => setNewDesc(e.target.value)}
        />
        <button
          type="submit"
          disabled={creating}
          className="flex items-center gap-2 self-start rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 px-4 py-2 text-sm font-medium transition-colors"
        >
          <Plus size={16} />
          {creating ? t("knowledge.creating") : t("knowledge.create")}
        </button>
      </form>

      <div className="flex flex-col gap-3">
        {topics.length === 0 && (
          <p className="text-gray-500 text-sm text-center py-10">{t("knowledge.empty")}</p>
        )}
        {topics.map((topic) => (
          <div key={topic.id} className="rounded-xl border border-gray-700 p-5 flex flex-col gap-3">
            <div className="flex items-start justify-between">
              <div>
                <p className="font-semibold">{topic.name}</p>
                {topic.description && <p className="text-sm text-gray-400">{topic.description}</p>}
              </div>
              <button
                onClick={() => handleDelete(topic.id)}
                className="text-gray-500 hover:text-red-400 transition-colors"
              >
                <Trash2 size={16} />
              </button>
            </div>

            <div className="flex items-center gap-3">
              <input
                type="file"
                accept=".pdf,.docx,.doc,.md,.txt,.rst"
                className="hidden"
                ref={(el) => { fileRefs.current[topic.id] = el; }}
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) handleUpload(topic.id, file);
                }}
              />
              <button
                onClick={() => fileRefs.current[topic.id]?.click()}
                disabled={uploadingId === topic.id}
                className={cn(
                  "flex items-center gap-2 rounded-lg border border-gray-600 px-3 py-1.5 text-xs hover:border-gray-400 transition-colors",
                  uploadingId === topic.id && "opacity-50 cursor-wait"
                )}
              >
                <Upload size={13} />
                {uploadingId === topic.id ? t("knowledge.uploading") : t("knowledge.upload")}
              </button>
              {uploadMsg[topic.id] && (
                <span className="text-xs text-green-400 flex items-center gap-1">
                  <FileText size={12} /> {uploadMsg[topic.id]}
                </span>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
