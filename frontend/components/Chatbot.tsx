"use client";
import { useState, useRef, useEffect } from 'react';
import { Send, MessageSquare, X, Bot, User } from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { api, errorText } from '@/lib/api';

export default function Chatbot() {
    const { user } = useAuth();
    return user && !user.must_change_password ? <ChatWindow key={user.user_id} /> : null;
}

function ChatWindow() {
    const [open, setOpen] = useState(false);
    const [messages, setMessages] = useState<Array<{ role: string; text: string; source?: string }>>([
        { role: 'assistant', text: 'Hello! Ask me how to do anything on this site.' }
    ]);
    const [input, setInput] = useState('');
    const [isLoading, setIsLoading] = useState(false);
    const messagesEndRef = useRef<HTMLDivElement>(null);

    const scrollToBottom = () => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    };

    useEffect(() => {
        if (open) scrollToBottom();
    }, [messages, open]);

    const toggleChat = () => setOpen(!open);

    const sendMessage = async () => {
        if (!input.trim() || isLoading) return;
        const userMsg = input.trim();
        setMessages((prev) => [...prev, { role: 'user', text: userMsg }]);
        setInput('');
        setIsLoading(true);

        try {
            const { reply, source } = await api<{ reply: string; source: string }>('/chat', { json: { message: userMsg } });
            setMessages((prev) => [...prev, { role: 'assistant', text: reply, source }]);
        } catch (e) {
            setMessages((prev) => [...prev, { role: 'assistant', text: errorText(e) }]);
        } finally {
            setIsLoading(false);
        }
    };

    return (
        <div className="font-sans">
            <button
                onClick={toggleChat}
                aria-expanded={open}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-md font-medium text-muted-foreground hover:text-primary hover:bg-primary/5 transition-colors"
            >
                <MessageSquare className="hidden sm:block h-4 w-4" /> Help
            </button>

            {open && (
                <div className="absolute top-16 right-4 w-[min(24rem,calc(100vw-2rem))] h-[min(500px,calc(100vh-6rem))] bg-background rounded-2xl flex flex-col shadow-2xl animate-premium-fade overflow-hidden border border-white/20">
                    {/* Header */}
                    <div className="p-4 bg-primary text-white flex items-center justify-between">
                        <div className="flex items-center gap-3">
                            <div className="w-10 h-10 rounded-full bg-white/20 flex items-center justify-center backdrop-blur-sm">
                                <Bot className="w-6 h-6" />
                            </div>
                            <div>
                                <h3 className="font-semibold text-sm">Help assistant</h3>
                                <p className="text-xs text-white/80">Questions about using EnsureVault</p>
                            </div>
                        </div>
                        <button onClick={() => setOpen(false)} aria-label="Close" className="hover:bg-white/10 p-1 rounded-lg transition-colors">
                            <X className="w-4 h-4" />
                        </button>
                    </div>

                    {/* Messages Container */}
                    <div className="flex-1 overflow-y-auto p-4 space-y-4 custom-scrollbar">
                        {messages.map((msg, i) => (
                            <div key={i} className={`flex ${msg.role === 'assistant' ? 'justify-start' : 'justify-end'} animate-premium-fade`}>
                                <div className={`flex gap-2 max-w-[85%] ${msg.role === 'assistant' ? 'flex-row' : 'flex-row-reverse'}`}>
                                    <div className={`w-8 h-8 rounded-full flex items-center justify-center shrink-0 shadow-sm ${msg.role === 'assistant' ? 'bg-indigo-100 text-primary' : 'bg-primary text-white'
                                        }`}>
                                        {msg.role === 'assistant' ? <Bot className="w-4 h-4" /> : <User className="w-4 h-4" />}
                                    </div>
                                    <div className={`p-3 rounded-2xl text-sm leading-relaxed shadow-sm ${msg.role === 'assistant'
                                        ? 'bg-white text-gray-800 rounded-tl-none'
                                        : 'bg-primary text-white rounded-tr-none'
                                        }`}>
                                        {msg.text}
                                        {msg.source && (
                                            <span className="block mt-1.5 text-[11px] text-gray-500">
                                                {msg.source === 'gemini' ? 'Written by Gemini, so check anything important' : 'From our help pages'}
                                            </span>
                                        )}
                                    </div>
                                </div>
                            </div>
                        ))}
                        {isLoading && (
                            <div className="flex justify-start animate-pulse">
                                <div className="flex gap-2 max-w-[85%] items-center">
                                    <div className="w-8 h-8 rounded-full bg-indigo-100 text-primary flex items-center justify-center shrink-0">
                                        <Bot className="w-4 h-4" />
                                    </div>
                                    <div className="flex gap-1.5 p-3 px-4 bg-white rounded-2xl rounded-tl-none shadow-sm">
                                        <div className="w-1.5 h-1.5 bg-gray-300 rounded-full animate-bounce"></div>
                                        <div className="w-1.5 h-1.5 bg-gray-300 rounded-full animate-bounce [animation-delay:0.2s]"></div>
                                        <div className="w-1.5 h-1.5 bg-gray-300 rounded-full animate-bounce [animation-delay:0.4s]"></div>
                                    </div>
                                </div>
                            </div>
                        )}
                        <div ref={messagesEndRef} />
                    </div>

                    {/* Input */}
                    <div className="p-4 bg-card border-t border-border rounded-b-2xl">
                        <div className="relative group">
                            <input
                                type="text"
                                value={input}
                                onKeyDown={(e) => e.key === 'Enter' && sendMessage()}
                                onChange={(e) => setInput(e.target.value)}
                                className="w-full bg-white border border-gray-200 rounded-xl px-4 py-3 pr-12 text-sm text-gray-900 placeholder:text-gray-500 focus:ring-2 focus:ring-primary/50 focus:border-primary outline-none transition-all shadow-sm"
                                placeholder="Ask a question"
                                aria-label="Your question"
                                maxLength={1000}
                            />
                            <button
                                onClick={sendMessage}
                                disabled={!input.trim() || isLoading}
                                aria-label="Send"
                                className="absolute right-2 top-1/2 -translate-y-1/2 p-2 text-primary hover:bg-white/10 rounded-lg transition-all disabled:opacity-30"
                            >
                                <Send className="w-5 h-5" />
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}
