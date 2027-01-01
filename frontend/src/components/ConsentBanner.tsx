"use client";

import { useState } from "react";
import { ShieldCheck } from "lucide-react";

interface ConsentBannerProps {
  accepted: boolean;
  onToggle: (nextValue: boolean) => void;
}

export function ConsentBanner({ accepted, onToggle }: ConsentBannerProps) {
  const [lang, setLang] = useState<"en" | "hi">("en");

  return (
    <section
      aria-labelledby="privacy-consent-heading"
      className="rounded-xl border border-slate-200 bg-white p-4 sm:p-5 shadow-sm"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-5 w-5 text-brand shrink-0" aria-hidden="true" />
          <h2 id="privacy-consent-heading" className="text-sm font-semibold text-slate-900">
            {lang === "en"
              ? "Your family's privacy comes first"
              : "आपकी निजी जानकारी पूरी तरह सुरक्षित है"}
          </h2>
        </div>
        <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
          <button
            type="button"
            onClick={() => setLang("en")}
            className={`min-h-[36px] rounded-md px-2.5 font-medium transition ${
              lang === "en" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"
            }`}
          >
            English
          </button>
          <button
            type="button"
            onClick={() => setLang("hi")}
            className={`min-h-[36px] rounded-md px-2.5 font-medium transition ${
              lang === "hi" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"
            }`}
          >
            हिन्दी
          </button>
        </div>
      </div>

      {lang === "en" ? (
        <ul className="mt-3 space-y-1.5 text-xs leading-relaxed text-slate-600">
          <li>1. Patient names, phone numbers, and IDs at the top of pages are hidden automatically.</li>
          <li>2. Uploaded pages stay encrypted and are deleted automatically after 24 hours (or anytime with one tap).</li>
          <li>3. Results give calm clarification questions for the billing desk, not legal or medical advice.</li>
        </ul>
      ) : (
        <ul className="mt-3 space-y-1.5 text-xs leading-relaxed text-slate-600">
          <li>1. बिल के ऊपर लिखा मरीज़ का नाम, फोन और आईडी अपने आप छिपा दिए जाते हैं।</li>
          <li>2. अपलोड की गई फ़ोटो एन्क्रिप्ट रहती हैं और 24 घंटे में (या आपके एक टैप से तुरंत) मिट जाती हैं।</li>
          <li>3. यह केवल बिलिंग काउंटर पर पूछने के लिए सरल सवाल तैयार करता है, कानूनी या डॉक्टरी सलाह नहीं है।</li>
        </ul>
      )}

      <label className="mt-4 flex min-h-[44px] cursor-pointer items-center gap-3 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-800 hover:bg-slate-100">
        <input
          type="checkbox"
          checked={accepted}
          onChange={(e) => onToggle(e.target.checked)}
          className="h-5 w-5 rounded border-slate-300 text-brand focus:ring-brand"
        />
        <span className="font-medium">
          {lang === "en"
            ? "I agree to check these pages privately and delete them automatically."
            : "मैं इन पन्नों की निजी जांच के लिए सहमत हूँ।"}
        </span>
      </label>
    </section>
  );
}
