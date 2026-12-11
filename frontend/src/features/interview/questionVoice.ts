/**
 * Reads an interview question aloud: the Gemini voice from the advisor first, the browser's own voice for the same
 * language if that fails. Without either the question stays on screen as text only.
 */
export type Playback = { done: Promise<'gemini' | 'browser' | 'silent'>; stop: () => void };

function browserVoice(language: 'vi' | 'en'): Promise<SpeechSynthesisVoice | null> {
  if (typeof window === 'undefined' || !('speechSynthesis' in window)) return Promise.resolve(null);
  const pick = () => window.speechSynthesis.getVoices().find(v => v.lang.toLowerCase().startsWith(language)) ?? null;
  const found = pick();
  if (found || window.speechSynthesis.getVoices().length) return Promise.resolve(found);
  // Chromium loads its voice list lazily.
  return new Promise(resolve => {
    const done = () => { window.speechSynthesis.removeEventListener('voiceschanged', done); resolve(pick()); };
    window.speechSynthesis.addEventListener('voiceschanged', done);
    window.setTimeout(done, 1000);
  });
}

export function playQuestion(load: () => Promise<Blob>, text: string, language: 'vi' | 'en'): Playback {
  let stopped = false;
  let audio: HTMLAudioElement | null = null;
  let url = '';
  let finish: (how: 'gemini' | 'browser' | 'silent') => void = () => undefined;
  const cleanup = () => { if (url) URL.revokeObjectURL(url); url = ''; };
  const done = new Promise<'gemini' | 'browser' | 'silent'>(resolve => { finish = how => { cleanup(); resolve(how); }; });

  let fellBack = false;
  async function viaBrowser() {
    if (fellBack) return;
    fellBack = true;
    const voice = await browserVoice(language);
    if (stopped) return finish('silent');
    if (!voice) return finish('silent');
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.voice = voice; utterance.lang = voice.lang; utterance.rate = 0.95;
    utterance.onend = () => finish('browser');
    utterance.onerror = () => finish('silent');
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utterance);
  }
  void (async () => {
    try {
      const blob = await load();
      if (stopped) return finish('silent');
      url = URL.createObjectURL(blob);
      audio = new Audio(url);
      audio.onended = () => finish('gemini');
      audio.onerror = () => { cleanup(); void viaBrowser(); };
      await audio.play();
    } catch {
      // Network/quota errors and blocked autoplay fall back to the browser voice.
      cleanup();
      if (!stopped) await viaBrowser();
    }
  })();
  return {
    done,
    stop() {
      stopped = true;
      audio?.pause();
      if (typeof window !== 'undefined' && 'speechSynthesis' in window) window.speechSynthesis.cancel();
      finish('silent');
    },
  };
}
