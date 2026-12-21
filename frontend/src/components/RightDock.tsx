import React from 'react';
import {
  FileText, Sparkles, Layers, MessageSquare, Share2,
  Bookmark, HelpCircle, Menu, Radio
} from 'lucide-react';

interface RightDockProps {
  onAudioStudioClick?: () => void;
  onHelpClick?: () => void;
}

export const RightDock: React.FC<RightDockProps> = ({
  onAudioStudioClick,
  onHelpClick
}) => {
  return (
    <div className="w-12 bg-[#ffffff] dark:bg-[#13151f] border-l border-[#e0e0e0] dark:border-[#262837] flex flex-col items-center py-3 justify-between h-[calc(100vh-56px)] select-none transition-colors">
      {/* Top Group */}
      <div className="flex flex-col items-center space-y-2">
        {/* Document notes */}
        <button
          title="Document Notes"
          className="w-8 h-8 rounded-full flex items-center justify-center text-[#5f6368] dark:text-[#94a3b8] hover:text-[#1f1f1f] dark:hover:text-white hover:bg-[#f1f3f4] dark:hover:bg-[#1e2130] transition"
        >
          <FileText className="w-4 h-4" />
        </button>

        {/* Audio Overview / Studio */}
        <button
          onClick={onAudioStudioClick}
          title="Audio Overview / Studio (Podcast Synthesis)"
          className="w-8 h-8 rounded-full flex items-center justify-center text-[#5f6368] dark:text-[#94a3b8] hover:text-[#1a73e8] dark:hover:text-[#60a5fa] hover:bg-[#e8f0fe] dark:hover:bg-[#1e293b] transition relative group"
        >
          <Sparkles className="w-4 h-4 text-[#1a73e8] dark:text-[#60a5fa]" />
        </button>

        {/* Study Guide & Cards */}
        <button
          title="Study Guide & Briefing Doc"
          className="w-8 h-8 rounded-full flex items-center justify-center text-[#5f6368] dark:text-[#94a3b8] hover:text-[#1f1f1f] dark:hover:text-white hover:bg-[#f1f3f4] dark:hover:bg-[#1e2130] transition"
        >
          <Layers className="w-4 h-4" />
        </button>

        {/* Chat Threads */}
        <button
          title="Chat History"
          className="w-8 h-8 rounded-full flex items-center justify-center text-[#5f6368] dark:text-[#94a3b8] hover:text-[#1f1f1f] dark:hover:text-white hover:bg-[#f1f3f4] dark:hover:bg-[#1e2130] transition"
        >
          <MessageSquare className="w-4 h-4" />
        </button>

        {/* Share */}
        <button
          title="Share notebook"
          className="w-8 h-8 rounded-full flex items-center justify-center text-[#5f6368] dark:text-[#94a3b8] hover:text-[#1f1f1f] dark:hover:text-white hover:bg-[#f1f3f4] dark:hover:bg-[#1e2130] transition"
        >
          <Share2 className="w-4 h-4" />
        </button>

        {/* Bookmarks */}
        <button
          title="Saved Citations & Bookmarks"
          className="w-8 h-8 rounded-full flex items-center justify-center text-[#5f6368] dark:text-[#94a3b8] hover:text-[#1f1f1f] dark:hover:text-white hover:bg-[#f1f3f4] dark:hover:bg-[#1e2130] transition"
        >
          <Bookmark className="w-4 h-4" />
        </button>
      </div>

      {/* Bottom Group */}
      <div className="flex flex-col items-center space-y-2">
        {/* Help / Shortcuts */}
        <button
          onClick={onHelpClick}
          title="Help & Shortcuts"
          className="w-8 h-8 rounded-full flex items-center justify-center text-[#5f6368] dark:text-[#94a3b8] hover:text-[#1f1f1f] dark:hover:text-white hover:bg-[#f1f3f4] dark:hover:bg-[#1e2130] transition font-bold text-xs"
        >
          [?]
        </button>

        {/* Drawer / Menu */}
        <button
          title="Workspace Menu"
          className="w-8 h-8 rounded-full flex items-center justify-center text-[#5f6368] dark:text-[#94a3b8] hover:text-[#1f1f1f] dark:hover:text-white hover:bg-[#f1f3f4] dark:hover:bg-[#1e2130] transition"
        >
          <Menu className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};