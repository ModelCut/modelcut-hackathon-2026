import { useRef, useState } from "react";
import { Mic, MicOff } from "lucide-react";
import { toast } from "sonner";
import { dictationLang, t } from "../lib/i18n";

// Browser speech recognition (no external cost). Appends transcript via onText.
export const VoiceButton = ({ onText, testId = "voice-btn" }) => {
  const [on, setOn] = useState(false);
  const rec = useRef(null);
  const toggle = () => {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {
      toast.error(t("Tu navegador no permite dictado por voz. Prueba con Chrome."));
      return;
    }
    if (on) {
      rec.current?.stop();
      return;
    }
    const r = new SR();
    r.lang = dictationLang(); // DEV-028c: es-CO en español, en-US en inglés
    r.interimResults = false;
    r.onresult = (e) => onText(Array.from(e.results).map((x) => x[0].transcript).join(" "));
    r.onend = () => setOn(false);
    r.onerror = () => setOn(false);
    rec.current = r;
    r.start();
    setOn(true);
  };
  return (
    <button type="button" data-testid={testId} onClick={toggle} title={t("Dictar por voz")} aria-label={t("Dictar por voz")}
      className={`inline-flex h-10 w-10 items-center justify-center rounded-full border transition-colors ${on ? "bg-[var(--mc-orange)] text-white border-transparent animate-pulse" : "bg-white hover:bg-[var(--mc-chestnut-soft)]"}`}>
      {on ? <MicOff size={18} /> : <Mic size={18} />}
    </button>
  );
};
