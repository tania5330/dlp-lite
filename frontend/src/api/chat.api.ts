import { client } from './client';

export interface ChatMsg {
  role: 'user' | 'assistant';
  content: string;
}

export const chatApi = {
  async send(messages: ChatMsg[], locale: string) {
    const { data } = await client.post('/chat', { messages, locale });
    return data as { reply: string; provider: string | null };
  },
  async voice(audio: Blob, locale: string, history: ChatMsg[]) {
    const form = new FormData();
    form.append('file', audio, 'voice.webm');
    form.append('locale', locale);
    form.append('history', JSON.stringify(history));
    const { data } = await client.post('/chat/voice', form, { timeout: 120_000 });
    return data as { transcript: string | null; reply: string };
  },
};
