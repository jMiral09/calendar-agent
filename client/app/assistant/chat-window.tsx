'use client'

import {useState, useRef, useEffect, KeyboardEvent} from 'react';
import ReactMarkdown from 'react-markdown';
import {
    IconArrowUp,
    IconCalendarEvent,
    IconSparkles,
} from '@tabler/icons-react';
import type {
    ChatEntry,
    ChatResponseBody,
    ConfirmationResponseBody,
    PendingCalendarConfirmation,
} from '@/lib/types';

export default function ChatWindow(){
    const[message, setMessage] = useState<string>('');
    const[chatLog, setChatLog] = useState<ChatEntry[]>([]);
    const [loading, setLoading] = useState<boolean>(false);
    const [pendingConfirmations, setPendingConfirmations] = useState<PendingCalendarConfirmation[]>([]);
    const chatEndRef = useRef<HTMLDivElement | null>(null);
    const suggestions = [
        'Schedule a standup',
        'Check my availability',
        'Summarize today',
    ];

    async function sendMessage():Promise<void>{
        const trimmed = message.trim();
        if(!trimmed || loading || pendingConfirmations.length > 0) return;

        const history = chatLog.slice(-20);
        setChatLog(prev =>[...prev,{role:'user', text:trimmed}]);
        setMessage('')
        setLoading(true)

        try {
            const res = await fetch("/api/assistant", {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({message:trimmed, history})
            })

            if (!res.ok) {
                const data: { error?: string } = await res.json();
                setChatLog(prev => [
                    ...prev,
                    {role: 'assistant', text: data.error ?? `Request failed (${res.status}).`}
                ]);
                return;
            }
            const data: ChatResponseBody = await res.json();
            setChatLog(prev=>[...prev,{role:'assistant', text:data.reply}])
            setPendingConfirmations(data.pending_confirmations);
        }catch (error) {
            console.error('Assistant request failed:', error);
            setChatLog(prev=>[
                ...prev,{role:'assistant', text:'Could not reach the assistant service. Please check that the server is running and try again.'}
            ])
        }finally{
            setLoading(false)
        }
    }

    async function resolveConfirmation(
        confirmation: PendingCalendarConfirmation,
        approved: boolean,
    ): Promise<void> {
        if (loading) return;
        setLoading(true);

        try {
            const res = await fetch('/api/assistant/confirm', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    confirmation_id: confirmation.confirmation_id,
                    approved,
                }),
            });

            if (!res.ok) {
                const data: { error?: string } = await res.json();
                setChatLog(prev => [
                    ...prev,
                    {role: 'assistant', text: data.error ?? `Confirmation failed (${res.status}).`}
                ]);
                return;
            }

            const data: ConfirmationResponseBody = await res.json();
            setChatLog(prev => [...prev, {role: 'assistant', text: data.reply}]);
            setPendingConfirmations(prev =>
                prev.filter(item => item.confirmation_id !== confirmation.confirmation_id)
            );
        } catch (error) {
            console.error('Calendar confirmation failed:', error);
            setChatLog(prev => [
                ...prev,
                {role: 'assistant', text: 'Could not verify the confirmation result. Check your calendar before trying again.'}
            ]);
        } finally {
            setLoading(false);
        }
    }

    useEffect(()=>{
        chatEndRef.current?.scrollIntoView({behavior:"smooth"});
    }, [chatLog])


    function handleKeyDown(e: KeyboardEvent<HTMLTextAreaElement>):void{
        if(e.key === "Enter"){
            if(!e.shiftKey){
                e.preventDefault();
                sendMessage();
            }
        }
    }

    return (
        <section className="chat-shell" aria-label="Calendar assistant">
            <header className="chat-header">
                <div className="brand">
                    <div className="brand-mark" aria-hidden="true">
                        <IconSparkles size={16} stroke={1.7} />
                    </div>
                    <div>
                        <p className="brand-name">NOVA</p>
                        <p className="brand-status"><span /> Calendar assistant</p>
                    </div>
                </div>
                <button
                    className="new-chat"
                    type="button"
                    onClick={() => setChatLog([])}
                    disabled={loading || pendingConfirmations.length > 0}
                    aria-label="Start new chat"
                >
                    New chat
                </button>
            </header>

            <div className="chat-body">
                {chatLog.length === 0 ? (
                    <div className="empty-state">
                        <div className="orb" aria-hidden="true">
                            <div className="orb-core"><IconCalendarEvent size={26} stroke={1.4} /></div>
                        </div>
                        <p className="eyebrow">Good afternoon</p>
                        <h1>How can I help<br />with your day?</h1>
                        <div className="suggestions" aria-label="Suggested prompts">
                            {suggestions.map((suggestion) => (
                                <button key={suggestion} type="button" onClick={() => setMessage(suggestion)}>
                                    {suggestion}
                                </button>
                            ))}
                        </div>
                    </div>
                ) : (
                    <div className="messages" role="log" aria-live="polite">
                        {chatLog.map((entry, i) => {
                            const isUser = entry.role === "user";
                            return (
                                <div key={i} className={`message-row ${isUser ? "message-user" : "message-assistant"}`}>
                                    {!isUser && (
                                        <div className="assistant-avatar" aria-hidden="true">
                                            <IconSparkles size={13} stroke={1.8} />
                                        </div>
                                    )}
                                    <div className="message-bubble">
                                        {isUser ? entry.text : <ReactMarkdown>{entry.text}</ReactMarkdown>}
                                    </div>
                                </div>
                            );
                        })}
                        {pendingConfirmations.map((confirmation) => (
                            <div className="confirmation-card" key={confirmation.confirmation_id}>
                                <div className="confirmation-copy">
                                    <p className="confirmation-label">Ready to add to your calendar?</p>
                                    <strong>{confirmation.title}</strong>
                                    <span>{confirmation.date} at {confirmation.time} · 1 hour · Asia/Manila</span>
                                </div>
                                <div className="confirmation-actions">
                                    <button
                                        type="button"
                                        className="confirm-button"
                                        onClick={() => resolveConfirmation(confirmation, true)}
                                        disabled={loading}
                                    >
                                        Confirm event
                                    </button>
                                    <button
                                        type="button"
                                        className="cancel-button"
                                        onClick={() => resolveConfirmation(confirmation, false)}
                                        disabled={loading}
                                    >
                                        Cancel
                                    </button>
                                </div>
                            </div>
                        ))}
                        {loading && (
                            <div className="message-row message-assistant">
                                <div className="assistant-avatar" aria-hidden="true">
                                    <IconSparkles size={13} stroke={1.8} />
                                </div>
                                <div className="typing" aria-label="Assistant is typing">
                                    <span /><span /><span />
                                </div>
                            </div>
                        )}
                        <div ref={chatEndRef} />
                    </div>
                )}
            </div>

            <div className="composer-wrap">
                <div className="composer">
                    <textarea
                        value={message}
                        onChange={(e) => setMessage(e.target.value)}
                        onKeyDown={handleKeyDown}
                        placeholder="Ask anything..."
                        disabled={loading || pendingConfirmations.length > 0}
                        rows={1}
                        aria-label="Message"
                    />
                    <button
                        onClick={sendMessage}
                        disabled={loading || pendingConfirmations.length > 0 || !message.trim()}
                        className="send-button"
                        type="button"
                        aria-label="Send message"
                    >
                        <IconArrowUp size={17} stroke={2} />
                    </button>
                </div>
                <p className="composer-note">NOVA can make changes to your calendar</p>
            </div>
        </section>
    )
}