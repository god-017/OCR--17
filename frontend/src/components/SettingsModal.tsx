import React, { useState, useEffect } from 'react';
import {
  X, ShieldCheck, Cpu, HardDrive, Key, Cloud, AlertTriangle,
  CheckCircle, RefreshCw, Zap, Server, Lock, ExternalLink
} from 'lucide-react';
import { OCRSettings, OCRUsage, ModelsOverview } from '../types';
import { api } from '../services/api';

interface SettingsModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSettingsChanged: () => void;
}

export const SettingsModal: React.FC<SettingsModalProps> = ({
  isOpen,
  onClose,
  onSettingsChanged
}) => {
  const [activeTab, setActiveTab] = useState<'ocr' | 'models' | 'baidu' | 'storage' | 'privacy'>('ocr');
  const [ocrSettings, setOcrSettings] = useState<OCRSettings | null>(null);
  const [ocrUsage, setOcrUsage] = useState<OCRUsage | null>(null);
  const [modelsData, setModelsData] = useState<ModelsOverview | null>(null);

  // Baidu Form State
  const [apiKey, setApiKey] = useState('');
  const [secretKey, setSecretKey] = useState('');
  const [monthlyLimitInput, setMonthlyLimitInput] = useState('2000');
  const [cloudConsent, setCloudConsent] = useState(false);
  const [isValidating, setIsValidating] = useState(false);
  const [validationResult, setValidationResult] = useState<{ is_valid: boolean; message: string } | null>(null);
  const [saveSuccessMsg, setSaveSuccessMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');

  useEffect(() => {
    if (isOpen) {
      loadAllSettings();
    }
  }, [isOpen]);

  const loadAllSettings = async () => {
    try {
      const [ocr, usage, models] = await Promise.all([
        api.getOcrSettings(),
        api.getOcrUsage(),
        api.getModels()
      ]);
      setOcrSettings(ocr);
      setOcrUsage(usage);
      setModelsData(models);
      setMonthlyLimitInput(String(ocr.baidu_monthly_limit));
      setCloudConsent(ocr.cloud_consent_given);
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to load settings');
    }
  };

  if (!isOpen) return null;

  const handleSwitchEngine = async (engine: 'local' | 'baidu') => {
    try {
      setErrorMsg('');
      const updated = await api.updateOcrSettings({ engine });
      setOcrSettings(updated);
      onSettingsChanged();
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to switch OCR engine');
    }
  };

  const handleSaveBaiduCredentials = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!apiKey.trim() || !secretKey.trim()) {
      setErrorMsg('API Key and Secret Key are required.');
      return;
    }
    setErrorMsg('');
    setSaveSuccessMsg('');
    try {
      await api.saveBaiduCredentials(apiKey, secretKey);
      setSaveSuccessMsg('Credentials securely saved in Windows Credential Manager.');
      setApiKey('');
      setSecretKey('');
      await loadAllSettings();
      onSettingsChanged();
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to save credentials.');
    }
  };

  const handleValidateBaidu = async () => {
    setIsValidating(true);
    setValidationResult(null);
    setErrorMsg('');
    try {
      const res = await api.validateBaiduCredentials(
        apiKey.trim() ? apiKey : undefined,
        secretKey.trim() ? secretKey : undefined
      );
      setValidationResult(res);
    } catch (err: any) {
      setValidationResult({ is_valid: false, message: err.message || 'Validation failed.' });
    } finally {
      setIsValidating(false);
    }
  };

  const handleRemoveBaiduCredentials = async () => {
    if (confirm('Are you sure you want to remove your Baidu API credentials? The engine will revert to Local OCR.')) {
      try {
        await api.removeBaiduCredentials();
        await loadAllSettings();
        onSettingsChanged();
      } catch (err: any) {
        setErrorMsg(err.message || 'Failed to remove credentials.');
      }
    }
  };

  const handleSaveQuotaLimit = async () => {
    const num = parseInt(monthlyLimitInput, 10);
    if (isNaN(num) || num < 1) {
      setErrorMsg('Limit must be a positive integer.');
      return;
    }
    try {
      const updated = await api.updateOcrSettings({
        baidu_monthly_limit: num,
        cloud_consent_given: cloudConsent
      });
      setOcrSettings(updated);
      setSaveSuccessMsg('OCR preferences updated.');
      setTimeout(() => setSaveSuccessMsg(''), 3000);
      onSettingsChanged();
    } catch (err: any) {
      setErrorMsg(err.message);
    }
  };

  const handleSelectModel = async (modelName: string) => {
    try {
      await api.selectModel(modelName);
      await loadAllSettings();
      onSettingsChanged();
    } catch (err: any) {
      setErrorMsg(err.message);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-xs flex items-center justify-center p-4">
      <div className="bg-white border border-[#dadce0] rounded-2xl w-full max-w-3xl max-h-[85vh] flex flex-col shadow-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-150 text-[#1f1f1f]">
        {/* Header */}
        <div className="px-6 py-4 border-b border-[#e0e0e0] flex items-center justify-between bg-[#f8f9fa]">
          <div className="flex items-center space-x-2.5">
            <ShieldCheck className="w-5 h-5 text-[#1a73e8]" />
            <h2 className="text-sm font-semibold text-[#1f1f1f]">Application Settings & Local Intelligence</h2>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-full text-[#5f6368] hover:text-[#1f1f1f] hover:bg-[#f1f3f4] transition-all"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Modal Body */}
        <div className="flex flex-1 overflow-hidden">
          {/* Tabs Sidebar */}
          <div className="w-52 border-r border-[#e0e0e0] bg-[#f8f9fa] p-3 space-y-1">
            <button
              onClick={() => setActiveTab('ocr')}
              className={`w-full text-left px-3 py-2 rounded-xl text-xs font-medium transition-all flex items-center space-x-2.5 ${
                activeTab === 'ocr' ? 'bg-[#e8f0fe] text-[#0b57d0] font-semibold' : 'text-[#444746] hover:bg-[#f1f3f4] hover:text-[#1f1f1f]'
              }`}
            >
              <Zap className="w-4 h-4 text-amber-500" />
              <span>OCR Engines</span>
            </button>
            <button
              onClick={() => setActiveTab('baidu')}
              className={`w-full text-left px-3 py-2 rounded-xl text-xs font-medium transition-all flex items-center space-x-2.5 ${
                activeTab === 'baidu' ? 'bg-[#e8f0fe] text-[#0b57d0] font-semibold' : 'text-[#444746] hover:bg-[#f1f3f4] hover:text-[#1f1f1f]'
              }`}
            >
              <Cloud className="w-4 h-4 text-[#1a73e8]" />
              <span>Baidu BYOK OCR</span>
            </button>
            <button
              onClick={() => setActiveTab('models')}
              className={`w-full text-left px-3 py-2 rounded-xl text-xs font-medium transition-all flex items-center space-x-2.5 ${
                activeTab === 'models' ? 'bg-[#e8f0fe] text-[#0b57d0] font-semibold' : 'text-[#444746] hover:bg-[#f1f3f4] hover:text-[#1f1f1f]'
              }`}
            >
              <Cpu className="w-4 h-4 text-purple-600" />
              <span>AI Models (Local)</span>
            </button>
            <button
              onClick={() => setActiveTab('storage')}
              className={`w-full text-left px-3 py-2 rounded-xl text-xs font-medium transition-all flex items-center space-x-2.5 ${
                activeTab === 'storage' ? 'bg-[#e8f0fe] text-[#0b57d0] font-semibold' : 'text-[#444746] hover:bg-[#f1f3f4] hover:text-[#1f1f1f]'
              }`}
            >
              <HardDrive className="w-4 h-4 text-emerald-600" />
              <span>Storage & Data</span>
            </button>
            <button
              onClick={() => setActiveTab('privacy')}
              className={`w-full text-left px-3 py-2 rounded-xl text-xs font-medium transition-all flex items-center space-x-2.5 ${
                activeTab === 'privacy' ? 'bg-[#e8f0fe] text-[#0b57d0] font-semibold' : 'text-[#444746] hover:bg-[#f1f3f4] hover:text-[#1f1f1f]'
              }`}
            >
              <Lock className="w-4 h-4 text-blue-600" />
              <span>Privacy Guarantee</span>
            </button>
          </div>

          {/* Tab Content */}
          <div className="flex-1 overflow-y-auto p-6 space-y-6 bg-white">
            {errorMsg && (
              <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/20 text-rose-300 text-xs flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 flex-shrink-0" />
                <span>{errorMsg}</span>
              </div>
            )}
            {saveSuccessMsg && (
              <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-emerald-300 text-xs flex items-center gap-2">
                <CheckCircle className="w-4 h-4 flex-shrink-0" />
                <span>{saveSuccessMsg}</span>
              </div>
            )}

            {/* TAB: OCR Engines */}
            {activeTab === 'ocr' && (
              <div className="space-y-5 text-xs">
                <div>
                  <h3 className="text-sm font-semibold text-white">OCR Engine Selection</h3>
                  <p className="text-slate-400 text-[11px] mt-0.5">
                    Select your preferred document text extraction engine. You can switch engines at any time.
                  </p>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {/* Engine A: Local OCR */}
                  <div
                    onClick={() => handleSwitchEngine('local')}
                    className={`p-4 rounded-xl border cursor-pointer transition-all ${
                      ocrSettings?.current_engine === 'local'
                        ? 'bg-indigo-950/30 border-indigo-500 shadow-md shadow-indigo-500/10'
                        : 'bg-[#151722] border-white/5 hover:border-white/10'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-white flex items-center gap-1.5">
                        <ShieldCheck className="w-4 h-4 text-emerald-400" />
                        Local OCR (Default)
                      </span>
                      {ocrSettings?.current_engine === 'local' && (
                        <span className="w-2 h-2 rounded-full bg-indigo-400"></span>
                      )}
                    </div>
                    <p className="text-[11px] text-slate-300 font-medium mt-1">PaddleOCR (PP-OCRv6 + PP-StructureV3)</p>
                    <p className="text-[11px] text-slate-400 mt-2">
                      100% private, on-device processing. No API keys or external network requests required.
                    </p>
                    <div className="mt-3 pt-2 border-t border-white/5 flex items-center text-[10px] text-emerald-400">
                      <span>✓ Completely Offline & Private</span>
                    </div>
                  </div>

                  {/* Engine B: Baidu Unlimited-OCR 2 */}
                  <div
                    onClick={() => {
                      if (!ocrSettings?.has_baidu_credentials) {
                        setActiveTab('baidu');
                      } else {
                        handleSwitchEngine('baidu');
                      }
                    }}
                    className={`p-4 rounded-xl border cursor-pointer transition-all ${
                      ocrSettings?.current_engine === 'baidu'
                        ? 'bg-indigo-950/30 border-indigo-500 shadow-md shadow-indigo-500/10'
                        : 'bg-[#151722] border-white/5 hover:border-white/10'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-white flex items-center gap-1.5">
                        <Cloud className="w-4 h-4 text-cyan-400" />
                        Baidu Unlimited-OCR 2
                      </span>
                      {ocrSettings?.current_engine === 'baidu' && (
                        <span className="w-2 h-2 rounded-full bg-indigo-400"></span>
                      )}
                    </div>
                    <p className="text-[11px] text-slate-300 font-medium mt-1">Bring Your Own Key (BYOK)</p>
                    <p className="text-[11px] text-slate-400 mt-2">
                      High-accuracy cloud OCR using your own Baidu credentials. Enforces 2,000 pages free quota safety stop.
                    </p>
                    <div className="mt-3 pt-2 border-t border-white/5 flex items-center justify-between text-[10px]">
                      <span className={ocrSettings?.has_baidu_credentials ? 'text-cyan-400' : 'text-amber-400'}>
                        {ocrSettings?.has_baidu_credentials ? '✓ Configured' : '⚠ Credentials Required'}
                      </span>
                      <span className="text-slate-400 underline">Configure &gt;</span>
                    </div>
                  </div>
                </div>

                {/* Quota Tracking Bar */}
                <div className="p-4 rounded-xl bg-[#141622] border border-white/5 space-y-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <h4 className="font-semibold text-slate-200">Baidu Monthly Usage Counter</h4>
                      <p className="text-[10px] text-slate-400">Locally tracked pages processed in {ocrUsage?.current_month}</p>
                    </div>
                    <span className="font-mono text-xs text-indigo-400">
                      {ocrUsage?.baidu_used || 0} / {ocrSettings?.baidu_monthly_limit || 2000} pages
                    </span>
                  </div>

                  <div className="w-full bg-white/5 h-2 rounded-full overflow-hidden">
                    <div
                      className="bg-gradient-to-r from-indigo-500 to-cyan-400 h-full transition-all duration-300"
                      style={{
                        width: `${Math.min(100, (((ocrUsage?.baidu_used || 0) / (ocrSettings?.baidu_monthly_limit || 2000)) * 100))}%`
                      }}
                    ></div>
                  </div>

                  <p className="text-[10px] text-slate-400 leading-normal">
                    <strong>Quota Safety:</strong> OpenNotebook AI automatically halts Baidu OCR calls and falls back to Local OCR if the configured limit is reached to ensure zero unexpected charges.
                  </p>
                </div>
              </div>
            )}

            {/* TAB: Baidu BYOK Configuration */}
            {activeTab === 'baidu' && (
              <div className="space-y-5 text-xs">
                <div>
                  <h3 className="text-sm font-semibold text-white">Baidu Unlimited-OCR 2 Configuration</h3>
                  <p className="text-slate-400 text-[11px] mt-0.5">
                    Enter your personal Baidu AI Open Platform API credentials. Credentials are encrypted and stored in Windows Credential Manager.
                  </p>
                </div>

                {/* Secure Notice */}
                <div className="p-3 rounded-lg bg-indigo-500/10 border border-indigo-500/20 text-indigo-300 text-[11px] space-y-1">
                  <p className="font-semibold flex items-center gap-1.5">
                    <Lock className="w-3.5 h-3.5" />
                    Secure OS Credential Storage
                  </p>
                  <p className="text-slate-300">
                    Your secrets are never logged, never exposed in client JavaScript, and never stored in plaintext. They are passed directly to official Baidu OAuth 2.0 endpoints.
                  </p>
                </div>

                {/* Credentials Form */}
                <form onSubmit={handleSaveBaiduCredentials} className="space-y-3">
                  <div>
                    <label className="block text-slate-300 font-medium mb-1">Baidu API Key (Client ID)</label>
                    <input
                      type="text"
                      value={apiKey}
                      onChange={e => setApiKey(e.target.value)}
                      placeholder={ocrSettings?.has_baidu_credentials ? '••••••••••••••••••••••••' : 'Enter your Baidu API Key'}
                      className="w-full bg-[#181a26] border border-white/10 rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500 font-mono"
                    />
                  </div>

                  <div>
                    <label className="block text-slate-300 font-medium mb-1">Baidu Secret Key (Client Secret)</label>
                    <input
                      type="password"
                      value={secretKey}
                      onChange={e => setSecretKey(e.target.value)}
                      placeholder={ocrSettings?.has_baidu_credentials ? '••••••••••••••••••••••••' : 'Enter your Baidu Secret Key'}
                      className="w-full bg-[#181a26] border border-white/10 rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500 font-mono"
                    />
                  </div>

                  {/* Cloud Processing Consent */}
                  <div className="p-3 rounded-lg bg-[#151722] border border-white/5 flex items-start space-x-3">
                    <input
                      type="checkbox"
                      id="cloudConsent"
                      checked={cloudConsent}
                      onChange={e => setCloudConsent(e.target.checked)}
                      className="mt-0.5 rounded border-white/20 bg-[#1e2130] text-indigo-600 focus:ring-0"
                    />
                    <label htmlFor="cloudConsent" className="text-[11px] text-slate-300 leading-normal">
                      <strong>Cloud Processing Consent:</strong> I understand that when using Baidu OCR, document images are transmitted to Baidu cloud servers for OCR processing.
                    </label>
                  </div>

                  {/* Monthly Personal Limit */}
                  <div>
                    <label className="block text-slate-300 font-medium mb-1">
                      Monthly Usage Cap (Locally Enforced Safety Limit)
                    </label>
                    <div className="flex items-center space-x-2">
                      <input
                        type="number"
                        min="1"
                        max="100000"
                        value={monthlyLimitInput}
                        onChange={e => setMonthlyLimitInput(e.target.value)}
                        className="w-32 bg-[#181a26] border border-white/10 rounded-lg px-3 py-1.5 text-xs text-white font-mono"
                      />
                      <span className="text-slate-400">pages / month (Free tier is 2,000 pages)</span>
                      <button
                        type="button"
                        onClick={handleSaveQuotaLimit}
                        className="px-2.5 py-1.5 rounded bg-white/5 hover:bg-white/10 text-slate-300 font-medium"
                      >
                        Apply Cap
                      </button>
                    </div>
                  </div>

                  {/* Buttons */}
                  <div className="pt-2 flex items-center space-x-3">
                    <button
                      type="submit"
                      className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-medium text-xs transition-all"
                    >
                      Save Credentials
                    </button>
                    <button
                      type="button"
                      onClick={handleValidateBaidu}
                      disabled={isValidating}
                      className="px-4 py-2 rounded-lg bg-white/5 hover:bg-white/10 text-slate-200 font-medium text-xs flex items-center space-x-1.5 transition-all"
                    >
                      {isValidating ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Zap className="w-3.5 h-3.5 text-amber-400" />}
                      <span>Test Connection</span>
                    </button>
                    {ocrSettings?.has_baidu_credentials && (
                      <button
                        type="button"
                        onClick={handleRemoveBaiduCredentials}
                        className="px-3 py-2 rounded-lg text-rose-400 hover:bg-rose-500/10 text-xs ml-auto"
                      >
                        Delete Stored Keys
                      </button>
                    )}
                  </div>
                </form>

                {/* Validation Feedback */}
                {validationResult && (
                  <div className={`p-3 rounded-lg border text-xs flex items-start gap-2 ${
                    validationResult.is_valid
                      ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-300'
                      : 'bg-rose-500/10 border-rose-500/20 text-rose-300'
                  }`}>
                    {validationResult.is_valid ? <CheckCircle className="w-4 h-4 flex-shrink-0 mt-0.5" /> : <AlertTriangle className="w-4 h-4 flex-shrink-0 mt-0.5" />}
                    <div>
                      <p className="font-semibold">{validationResult.is_valid ? 'Validation Succeeded' : 'Validation Failed'}</p>
                      <p className="text-[11px] mt-0.5">{validationResult.message}</p>
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* TAB: Local AI Models */}
            {activeTab === 'models' && (
              <div className="space-y-5 text-xs">
                <div>
                  <h3 className="text-sm font-semibold text-white">Local AI Inference (Ollama)</h3>
                  <p className="text-slate-400 text-[11px] mt-0.5">
                    Zero cloud API dependencies. Runs on your laptop using quantized local language models.
                  </p>
                </div>

                {/* Hardware Spec Card */}
                <div className="p-3 rounded-xl bg-[#141622] border border-white/5 space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-200 flex items-center gap-1.5">
                      <Cpu className="w-4 h-4 text-indigo-400" />
                      Detected Target Hardware Profile
                    </span>
                    <span className="text-[10px] text-emerald-400 font-mono bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20">
                      RTX 3050 (6GB VRAM) + 24GB RAM
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-400 pt-1">
                    Optimized for 3B/4B quantized models (e.g., Llama 3.2 3B or Qwen 2.5 3B). Models execute with GPU acceleration and spill over smoothly to system RAM if required.
                  </p>
                </div>

                {/* Runtime Status */}
                <div className="flex items-center justify-between p-3 rounded-lg bg-[#181a26] border border-white/5">
                  <div className="flex items-center space-x-2.5">
                    <Server className="w-4 h-4 text-slate-400" />
                    <div>
                      <p className="font-medium text-slate-200">Local Inference Runtime</p>
                      <p className="text-[10px] text-slate-400">
                        {modelsData?.runtime_installed
                          ? `Ollama v${modelsData.runtime_version} Active on http://127.0.0.1:11434`
                          : 'Ollama is currently offline at http://127.0.0.1:11434'}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center space-x-2">
                    <button
                      type="button"
                      onClick={async () => {
                        const m = await api.getModels(true);
                        setModelsData(m);
                      }}
                      className="px-2 py-1 rounded bg-white/5 hover:bg-white/10 text-slate-300 text-[10px] flex items-center gap-1 transition-all"
                    >
                      <RefreshCw className="w-3 h-3 text-indigo-400" />
                      <span>Refresh Status</span>
                    </button>
                    <span className={`text-[10px] px-2 py-0.5 rounded font-mono ${
                      modelsData?.runtime_installed ? 'text-emerald-400 bg-emerald-500/10' : 'text-amber-400 bg-amber-500/10'
                    }`}>
                      {modelsData?.runtime_installed ? 'RUNNING' : 'STANDBY'}
                    </span>
                  </div>
                </div>

                {/* Setup Instructions Banner if Offline */}
                {!modelsData?.runtime_installed && (
                  <div className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/20 text-xs space-y-2.5">
                    <div className="flex items-center gap-2 text-amber-300 font-semibold">
                      <AlertTriangle className="w-4 h-4 flex-shrink-0" />
                      <span>Ollama is not running on your computer</span>
                    </div>
                    <p className="text-slate-300 text-[11px] leading-relaxed">
                      OpenNotebook AI uses <strong>Ollama</strong> for 100% private on-device generative reasoning without any external API keys. Follow these quick steps to enable local AI:
                    </p>
                    <div className="space-y-1.5 text-[11px] text-slate-300 pl-1">
                      <p>
                        <strong>1. Install Ollama:</strong> Download from <a href="https://ollama.com/download/windows" target="_blank" rel="noreferrer" className="text-cyan-400 underline inline-flex items-center gap-0.5">ollama.com <ExternalLink className="w-2.5 h-2.5" /></a> or run: <code className="bg-black/30 px-1.5 py-0.5 rounded font-mono text-cyan-300">winget install Ollama.Ollama</code>
                      </p>
                      <p>
                        <strong>2. Download 3B Model:</strong> Open PowerShell or Terminal and run: <br />
                        <code className="bg-black/30 px-1.5 py-0.5 rounded font-mono text-cyan-300 inline-block mt-0.5">ollama run llama3.2:3b</code>
                      </p>
                      <p>
                        <strong>3. Reconnect:</strong> Once the model starts, click <strong>Refresh Status</strong> above.
                      </p>
                    </div>
                    <div className="pt-1 border-t border-amber-500/20 text-[10px] text-slate-400">
                      ℹ️ <strong>Note:</strong> Document upload, Local OCR (PaddleOCR), and Hybrid Search continue working 100% offline without Ollama.
                    </div>
                  </div>
                )}

                {/* Available Models List */}
                <div className="space-y-2">
                  <h4 className="font-semibold text-slate-300">Model Selection</h4>
                  {modelsData?.available_models.map(m => {
                    const isSelected = modelsData.current_model === m.name;
                    return (
                      <div
                        key={m.name}
                        onClick={() => handleSelectModel(m.name)}
                        className={`p-3 rounded-lg border cursor-pointer transition-all flex items-center justify-between ${
                          isSelected
                            ? 'bg-indigo-950/40 border-indigo-500'
                            : 'bg-[#151722] border-white/5 hover:border-white/10'
                        }`}
                      >
                        <div>
                          <div className="flex items-center space-x-2">
                            <span className="font-semibold text-slate-200 font-mono">{m.name}</span>
                            {m.is_recommended && (
                              <span className="text-[9px] bg-indigo-500/20 text-indigo-400 px-1.5 py-0.5 rounded font-semibold uppercase">
                                Recommended for 6GB VRAM
                              </span>
                            )}
                            {m.size && <span className="text-[10px] text-slate-500 font-mono">({m.size})</span>}
                          </div>
                          <p className="text-[11px] text-slate-400 mt-1">{m.description}</p>
                        </div>
                        {isSelected && (
                          <span className="text-[11px] text-indigo-400 font-semibold">Active</span>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {/* TAB: Storage */}
            {activeTab === 'storage' && (
              <div className="space-y-4 text-xs">
                <div>
                  <h3 className="text-sm font-semibold text-white">Storage & Local Database</h3>
                  <p className="text-slate-400 text-[11px] mt-0.5">
                    All document text, pages, embeddings, and chat histories reside locally on your Windows file system.
                  </p>
                </div>

                <div className="p-4 rounded-xl bg-[#151722] border border-white/5 space-y-3 font-mono text-[11px]">
                  <div>
                    <span className="text-slate-400">Database Engine:</span>
                    <p className="text-slate-200">SQLite 3 + FTS5 Full-Text Index (WAL Mode)</p>
                  </div>
                  <div>
                    <span className="text-slate-400">Local Vector Embeddings:</span>
                    <p className="text-slate-200">384-dimensional normalized subword hash & local embeddings</p>
                  </div>
                  <div>
                    <span className="text-slate-400">Default AppData Location:</span>
                    <p className="text-indigo-400 truncate">%APPDATA%\OpenNotebookAI\opennotebook.db</p>
                  </div>
                </div>
              </div>
            )}

            {/* TAB: Privacy */}
            {activeTab === 'privacy' && (
              <div className="space-y-4 text-xs">
                <div>
                  <h3 className="text-sm font-semibold text-white">Privacy Guarantee</h3>
                  <p className="text-slate-400 text-[11px] mt-0.5">
                    How OpenNotebook AI protects your confidential documents.
                  </p>
                </div>

                <div className="space-y-3">
                  <div className="p-3 rounded-lg bg-[#141622] border border-white/5 space-y-1">
                    <p className="font-semibold text-emerald-400 flex items-center gap-1.5">
                      <ShieldCheck className="w-4 h-4" />
                      1. Zero Cloud Telemetry & Default Local Processing
                    </p>
                    <p className="text-slate-400 text-[11px] leading-relaxed">
                      In Local OCR mode, 100% of text extraction, embeddings, and RAG question answering execute on your local CPU and NVIDIA GPU. No document text or embeddings leave your computer.
                    </p>
                  </div>

                  <div className="p-3 rounded-lg bg-[#141622] border border-white/5 space-y-1">
                    <p className="font-semibold text-cyan-400 flex items-center gap-1.5">
                      <Cloud className="w-4 h-4" />
                      2. Explicit Cloud Consent for Baidu Unlimited-OCR 2
                    </p>
                    <p className="text-slate-400 text-[11px] leading-relaxed">
                      Cloud OCR is strictly opt-in using your own personal credentials. You must explicitly consent before any image is transmitted to Baidu cloud servers.
                    </p>
                  </div>

                  <div className="p-3 rounded-lg bg-[#141622] border border-white/5 space-y-1">
                    <p className="font-semibold text-indigo-400 flex items-center gap-1.5">
                      <Lock className="w-4 h-4" />
                      3. Local Credential Isolation
                    </p>
                    <p className="text-slate-400 text-[11px] leading-relaxed">
                      API credentials are encrypted within Windows Credential Manager. Secrets are never printed in application logs or stored in plaintext database fields.
                    </p>
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
