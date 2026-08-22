import React, { useState, useRef } from "react";
import { Upload, FileSpreadsheet, FileJson, X, Loader2, CircleAlert, CircleCheck, Hash } from "lucide-react";

// Point this at your Django backend.
const API_URL = "http://localhost:8000/api/upload/";

export default function MigrationUploader() {
  const [files, setFiles] = useState([]);
  const [status, setStatus] = useState("idle"); // idle | uploading | done | error
  const [errorMsg, setErrorMsg] = useState("");
  const [serverErrors, setServerErrors] = useState([]);
  const [resultFilename, setResultFilename] = useState("");
  const [activeFormat, setActiveFormat] = useState(null); // "excel" | "json" | null

  const [jcStart, setJcStart] = useState("1");
  const [custStart, setCustStart] = useState("1");
  const [presStart, setPresStart] = useState("1");
  const [createdBy, setCreatedBy] = useState("");
  const [storeId, setStoreId] = useState("");
  const [storeNumber, setStoreNumber] = useState("");
  const [testedByName, setTestedByName] = useState("");

  const inputRef = useRef(null);

  function addFiles(fileList) {
    const incoming = Array.from(fileList);
    setFiles((prev) => {
      const existingNames = new Set(prev.map((f) => f.name + f.size));
      const merged = [...prev];
      for (const f of incoming) {
        if (!existingNames.has(f.name + f.size)) merged.push(f);
      }
      return merged;
    });
    setStatus("idle");
    setErrorMsg("");
    setServerErrors([]);
  }

  function handleDrop(e) {
    e.preventDefault();
    e.stopPropagation();
    addFiles(e.dataTransfer.files);
  }

  function removeFile(idx) {
    setFiles((prev) => prev.filter((_, i) => i !== idx));
  }

  async function runMigration(format) {
    if (files.length === 0) return;
    setActiveFormat(format);
    setStatus("uploading");
    setErrorMsg("");
    setServerErrors([]);

    const formData = new FormData();
    files.forEach((f) => formData.append("files", f));
    formData.append("format", format);
    formData.append("jcStart", jcStart || "1");
    formData.append("custStart", custStart || "1");
    formData.append("presStart", presStart || "1");
    formData.append("created_by", createdBy);
    formData.append("storeId", storeId);
    formData.append("storeNumber", storeNumber);
    formData.append("testedByName", testedByName);

    try {
      const res = await fetch(API_URL, {
        method: "POST",
        body: formData,
      });

      const contentType = res.headers.get("content-type") || "";

      if (contentType.includes("application/json")) {
        // Only happens when nothing was produced at all (no valid files)
        const data = await res.json();
        setServerErrors(data.errors || []);
        setErrorMsg("No output files were generated.");
        setStatus("error");
        return;
      }

      if (!res.ok) {
        setErrorMsg(`Request failed with status ${res.status}.`);
        setStatus("error");
        return;
      }

      const blob = await res.blob();
      const disposition = res.headers.get("content-disposition") || "";
      const match = disposition.match(/filename="?([^"]+)"?/);
      const filename = match ? match[1] : `migration_output_${format}.zip`;

      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);

      setResultFilename(filename);
      setStatus("done");
    } catch (err) {
      setErrorMsg("Couldn't reach the server. Check that the API is running and reachable.");
      setStatus("error");
    }
  }

  function reset() {
    setFiles([]);
    setStatus("idle");
    setErrorMsg("");
    setServerErrors([]);
    setResultFilename("");
    setActiveFormat(null);
  }

  function handleNumberChange(setter) {
    return (e) => {
      const v = e.target.value;
      if (v === "" || /^[0-9]+$/.test(v)) setter(v);
    };
  }

  return (
    <div className="min-h-screen bg-orange-50 flex items-start justify-center p-8">
      <div className="w-full max-w-xl">
        <div className="mb-6">
          <h1 className="text-xl font-semibold text-blue-900">Data migration tool</h1>
          <p className="text-sm text-orange-900/60 mt-1">
            Upload a sales report file to generate job card, product, prescription, and status sheets.
          </p>
        </div>

        <div className="bg-white border border-orange-200 rounded-xl p-6 shadow-sm">
          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={handleDrop}
            onClick={() => inputRef.current?.click()}
            className="border-2 border-dashed border-orange-300 bg-orange-50/60 rounded-lg py-10 flex flex-col items-center justify-center cursor-pointer hover:border-blue-400 hover:bg-orange-50 transition-colors"
          >
            <Upload className="w-6 h-6 text-blue-500 mb-2" />
            <p className="text-sm text-orange-900/80">
              <span className="font-medium text-blue-800">Click to upload</span> or drag and drop
            </p>
            <p className="text-xs text-orange-900/40 mt-1">.xlsx or .xls files</p>
            <input
              ref={inputRef}
              type="file"
              multiple
              accept=".xlsx,.xls"
              className="hidden"
              onChange={(e) => addFiles(e.target.files)}
            />
          </div>

          {files.length > 0 && (
            <ul className="mt-4 space-y-2">
              {files.map((f, idx) => (
                <li
                  key={f.name + f.size}
                  className="flex items-center justify-between px-3 py-2 bg-blue-50 border border-blue-100 rounded-lg"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <FileSpreadsheet className="w-4 h-4 text-blue-500 shrink-0" />
                    <span className="text-sm text-blue-900 truncate">{f.name}</span>
                    <span className="text-xs text-blue-500/70 shrink-0">
                      {(f.size / 1024).toFixed(0)} KB
                    </span>
                  </div>
                  <button
                    onClick={() => removeFile(idx)}
                    className="text-blue-400 hover:text-blue-800 shrink-0 ml-2"
                    aria-label={`Remove ${f.name}`}
                  >
                    <X className="w-4 h-4" />
                  </button>
                </li>
              ))}
            </ul>
          )}

          <div className="mt-5 border border-orange-200 rounded-lg p-4 bg-orange-50/50">
            <div className="flex items-center gap-1.5 mb-3">
              <Hash className="w-3.5 h-3.5 text-orange-900/50" />
              <span className="text-xs font-semibold uppercase tracking-wide text-orange-900/60">
                Auto numbering settings
              </span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <label className="block">
                <span className="text-xs text-orange-900/70 mb-1 block">JC Number start</span>
                <div className="flex items-center gap-1">
                  <span className="text-xs text-blue-500 shrink-0">JC-</span>
                  <input
                    type="text"
                    inputMode="numeric"
                    value={jcStart}
                    onChange={handleNumberChange(setJcStart)}
                    placeholder="1"
                    className="w-full text-sm px-2 py-1.5 rounded-md border border-blue-200 bg-white text-blue-900 focus:outline-none focus:ring-2 focus:ring-blue-300"
                  />
                </div>
              </label>

              <label className="block">
                <span className="text-xs text-orange-900/70 mb-1 block">Customer Number start</span>
                <div className="flex items-center gap-1">
                  <span className="text-xs text-blue-500 shrink-0">cust-</span>
                  <input
                    type="text"
                    inputMode="numeric"
                    value={custStart}
                    onChange={handleNumberChange(setCustStart)}
                    placeholder="1"
                    className="w-full text-sm px-2 py-1.5 rounded-md border border-blue-200 bg-white text-blue-900 focus:outline-none focus:ring-2 focus:ring-blue-300"
                  />
                </div>
              </label>

              <label className="block">
                <span className="text-xs text-orange-900/70 mb-1 block">Prescription Number start</span>
                <div className="flex items-center gap-1">
                  <span className="text-xs text-blue-500 shrink-0">pres-</span>
                  <input
                    type="text"
                    inputMode="numeric"
                    value={presStart}
                    onChange={handleNumberChange(setPresStart)}
                    placeholder="1"
                    className="w-full text-sm px-2 py-1.5 rounded-md border border-blue-200 bg-white text-blue-900 focus:outline-none focus:ring-2 focus:ring-blue-300"
                  />
                </div>
              </label>
            </div>
          </div>
          <div className="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-3">
  <label className="block">
    <span className="text-xs text-orange-900/70 mb-1 block">
      Created By (MongoDB ObjectId)
    </span>
    <input
      type="text"
      value={createdBy}
      onChange={(e) => setCreatedBy(e.target.value)}
      placeholder="69cfab527b054521e07390dd"
      className="w-full text-sm px-2 py-1.5 rounded-md border border-blue-200 bg-white text-blue-900 focus:outline-none focus:ring-2 focus:ring-blue-300"
    />
  </label>

  <label className="block">
    <span className="text-xs text-orange-900/70 mb-1 block">
      Store ID (MongoDB ObjectId)
    </span>
    <input
      type="text"
      value={storeId}
      onChange={(e) => setStoreId(e.target.value)}
      placeholder="69cfab527b054521e07390dd"
      className="w-full text-sm px-2 py-1.5 rounded-md border border-blue-200 bg-white text-blue-900 focus:outline-none focus:ring-2 focus:ring-blue-300"
    />
  </label>

  <label className="block">
    <span className="text-xs text-orange-900/70 mb-1 block">
      Store Number
    </span>
    <input
      type="text"
      value={storeNumber}
      onChange={(e) => setStoreNumber(e.target.value)}
      placeholder="store-1"
      className="w-full text-sm px-2 py-1.5 rounded-md border border-blue-200 bg-white text-blue-900 focus:outline-none focus:ring-2 focus:ring-blue-300"
    />
  </label>

  <label className="block">
    <span className="text-xs text-orange-900/70 mb-1 block">
      Tested By Name
    </span>
    <input
      type="text"
      value={testedByName}
      onChange={(e) => setTestedByName(e.target.value)}
      placeholder="e.g. Dr. Sharma"
      className="w-full text-sm px-2 py-1.5 rounded-md border border-blue-200 bg-white text-blue-900 focus:outline-none focus:ring-2 focus:ring-blue-300"
    />
  </label>
</div>

          <div className="mt-5 flex flex-wrap items-center gap-3">
            <button
              onClick={() => runMigration("excel")}
              disabled={files.length === 0 || status === "uploading"}
              className="flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-medium disabled:opacity-40 disabled:cursor-not-allowed hover:bg-blue-700 transition-colors"
            >
              {status === "uploading" && activeFormat === "excel" ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Getting Excel files...
                </>
              ) : (
                <>
                  <FileSpreadsheet className="w-4 h-4" />
                  Give me Excel files
                </>
              )}
            </button>

            <button
              onClick={() => runMigration("json")}
              disabled={files.length === 0 || status === "uploading"}
              className="flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-medium disabled:opacity-40 disabled:cursor-not-allowed hover:bg-blue-700 transition-colors"
            >
              {status === "uploading" && activeFormat === "json" ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Getting JSON files...
                </>
              ) : (
                <>
                  <FileJson className="w-4 h-4" />
                  Give me JSON files
                </>
              )}
            </button>

            {files.length > 0 && status !== "uploading" && (
              <button
                onClick={reset}
                className="text-sm text-orange-900/60 hover:text-orange-900"
              >
                Clear
              </button>
            )}
          </div>

          {status === "done" && (
            <div className="mt-4 flex items-start gap-2 bg-green-50 border border-green-100 rounded-lg px-3 py-2">
              <CircleCheck className="w-4 h-4 text-green-600 mt-0.5 shrink-0" />
              <p className="text-sm text-green-800">
                {resultFilename
                  ? `Downloaded ${resultFilename}.`
                  : "Migration finished, but no files were produced."}
              </p>
            </div>
          )}

          {status === "error" && (errorMsg || serverErrors.length > 0) && (
            <div className="mt-4 bg-red-50 border border-red-100 rounded-lg px-3 py-2">
              <div className="flex items-start gap-2">
                <CircleAlert className="w-4 h-4 text-red-600 mt-0.5 shrink-0" />
                <div className="min-w-0">
                  {errorMsg && <p className="text-sm text-red-800">{errorMsg}</p>}
                  {serverErrors.length > 0 && (
                    <ul className="mt-1 space-y-1">
                      {serverErrors.map((e, i) => (
                        <li key={i} className="text-xs text-red-700 break-words">
                          {e}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}