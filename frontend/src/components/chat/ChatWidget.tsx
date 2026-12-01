import { useEffect, useRef, useState } from 'react';
import { Bot, Eraser, Loader2, MessageCircle, Mic, Send, Square, User, X } from 'lucide-react';
import { chatApi, ChatMsg } from '@/api/chat.api';
import { useI18n } from '@/lib/i18n';
import { cn } from '@/lib/cn';

function speak(text: string, locale: 'es' | 'en') {
  if (!('speechSynthesis' in window)) return;
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = locale === 'en' ? 'en-US' : 'es-ES';
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(utterance);
}

export function ChatWidget() {
  const { t, locale } = useI18n();
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMsg[]>([]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [recording, setRecording] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const scrollRef = useRef<HTMLDivElement>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);

  useEffect(() => {
    if (open && messages.length === 0) {
      setMessages([{ role: 'assistant', content: t('chat.welcome') }]);
    }
  }, [open, messages.length, t]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' });
  }, [messages, busy]);

  const sendText = async () => {
    const text = input.trim();
    if (!text || busy) return;
    const next: ChatMsg[] = [...messages, { role: 'user', content: text }];
    setMessages(next);
    setInput('');
    setError(null);
    setBusy(true);
    try {
      const res = await chatApi.send(next, locale);
      setMessages((m) => [...m, { role: 'assistant', content: res.reply }]);
    } catch {
      setError(t('chat.textError'));
    } finally {
      setBusy(false);
    }
  };

  const sendVoice = async (blob: Blob) => {
    setError(null);
    setBusy(true);
    try {
      const history = messages.filter((m) => m.role === 'user' || m.role === 'assistant');
      const res = await chatApi.voice(blob, locale, history);
      const userText = res.transcript ?? '🎙️';
      setMessages((m) => [...m, { role: 'user', content: userText }, { role: 'assistant', content: res.reply }]);
      speak(res.reply, locale);
    } catch {
      setError(t('chat.voiceError'));
    } finally {
      setBusy(false);
    }
  };

  const startRecording = async () => {
    if (busy || recording) return;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      chunksRef.current = [];
      const recorder = new MediaRecorder(stream);
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      recorder.onstop = async () => {
        streamRef.current?.getTracks().forEach((track) => track.stop());
        setRecording(false);
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || 'audio/webm' });
        if (blob.size > 0) await sendVoice(blob);
      };
      recorderRef.current = recorder;
      recorder.start();
      setRecording(true);
    } catch {
      setError(t('chat.voiceError'));
    }
  };

  const stopRecording = () => recorderRef.current?.stop();

  const clearChat = () => {
    window.speechSynthesis?.cancel();
    setMessages([{ role: 'assistant', content: t('chat.welcome') }]);
    setError(null);
  };

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        title={open ? t('chat.close') : t('chat.open')}
        className="fixed bottom-6 right-6 z-40 flex h-14 w-14 items-center justify-center rounded-full bg-brand-600 text-white shadow-lg shadow-brand-500/30 transition hover:bg-brand-700"
      >
        {open ? <X className="h-6 w-6" /> : <MessageCircle className="h-6 w-6" />}
      </button>

      {open && (
        <div className="fixed bottom-24 right-6 z-40 flex h-[32rem] w-[24rem] max-w-[calc(100vw-3rem)] flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-slate-900">
          <header className="flex items-center justify-between gap-2 border-b border-slate-100 px-4 py-3 dark:border-slate-800">
            <div className="flex items-center gap-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600 text-white">
                <Bot className="h-4 w-4" />
              </div>
              <div>
                <p className="text-sm font-semibold text-slate-800 dark:text-slate-100">{t('chat.title')}</p>
                <p className="text-[11px] text-slate-400">Gemini · voz y texto</p>
              </div>
            </div>
            <div className="flex items-center gap-1">
              <button type="button" className="btn-ghost h-8 w-8 p-0" title={t('chat.clear')} onClick={clearChat}>
                <Eraser className="h-4 w-4" />
              </button>
              <button type="button" className="btn-ghost h-8 w-8 p-0" title={t('chat.close')} onClick={() => setOpen(false)}>
                <X className="h-4 w-4" />
              </button>
            </div>
          </header>

          <div ref={scrollRef} className="flex-1 space-y-3 overflow-y-auto bg-slate-50/60 p-4 dark:bg-slate-950/40">
            {messages.map((m, i) => (
              <div key={i} className={cn('flex items-start gap-2', m.role === 'user' && 'flex-row-reverse')}>
                <div
                  className={cn(
                    'flex h-7 w-7 shrink-0 items-center justify-center rounded-full',
                    m.role === 'user'
                      ? 'bg-slate-200 text-slate-600 dark:bg-slate-700 dark:text-slate-200'
                      : 'bg-brand-600 text-white',
                  )}
                >
                  {m.role === 'user' ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
                </div>
                <div
                  className={cn(
                    'max-w-[78%] whitespace-pre-wrap rounded-2xl px-3.5 py-2 text-sm',
                    m.role === 'user'
                      ? 'bg-brand-600 text-white'
                      : 'border border-slate-200 bg-white text-slate-700 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200',
                  )}
                >
                  {m.content}
                </div>
              </div>
            ))}
            {busy && (
              <div className="flex items-center gap-2 text-xs text-slate-400">
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                {t('chat.thinking')}
              </div>
            )}
            {error && (
              <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-600 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300">
                {error}
              </p>
            )}
          </div>

          <div className="border-t border-slate-100 p-3 dark:border-slate-800">
            {recording && (
              <p className="mb-2 flex items-center gap-2 text-xs font-medium text-red-600 dark:text-red-400">
                <span className="h-2 w-2 animate-pulse rounded-full bg-red-500" />
                {t('chat.recording')}
              </p>
            )}
            <div className="flex items-end gap-2">
              <input
                className="input flex-1"
                placeholder={t('chat.placeholder')}
                value={input}
                disabled={busy}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    void sendText();
                  }
                }}
              />
              <button
                type="button"
                className={cn('btn h-9 w-9 shrink-0 p-0', recording ? 'btn-danger' : 'btn-secondary')}
                title={recording ? t('chat.stop') : t('chat.speak')}
                disabled={busy}
                onClick={() => (recording ? stopRecording() : void startRecording())}
              >
                {recording ? <Square className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
              </button>
              <button
                type="button"
                className="btn-primary h-9 w-9 shrink-0 p-0"
                title={t('chat.send')}
                disabled={busy || !input.trim()}
                onClick={() => void sendText()}
              >
                <Send className="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
