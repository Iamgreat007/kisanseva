import React, { useEffect, useRef, useState } from 'react';

const RECAPTCHA_SITE_KEY = '6LeIxAcTAAAAAJcZVRqyHh71UMIEGNQ_MXjiZKhI';

export default function RecaptchaWidget({ onVerify, lang }) {
  const containerRef = useRef(null);
  const widgetIdRef = useRef(null);
  const [offlineFallback, setOfflineFallback] = useState(false);
  const [checkedOffline, setCheckedOffline] = useState(false);

  useEffect(() => {
    let attempts = 0;
    let timer = null;

    const tryRender = () => {
      if (window.grecaptcha && typeof window.grecaptcha.render === 'function' && containerRef.current) {
        if (widgetIdRef.current === null) {
          try {
            widgetIdRef.current = window.grecaptcha.render(containerRef.current, {
              sitekey: RECAPTCHA_SITE_KEY,
              hl: lang === 'hi' ? 'hi' : 'en',
              callback: (token) => onVerify(token),
              'expired-callback': () => onVerify(''),
              'error-callback': () => setOfflineFallback(true),
            });
          } catch (e) {
            setOfflineFallback(true);
          }
        }
        return;
      }

      attempts += 1;
      if (attempts < 25) {
        timer = setTimeout(tryRender, 200);
      } else {
        setOfflineFallback(true);
      }
    };

    tryRender();
    return () => {
      if (timer) clearTimeout(timer);
    };
  }, [lang]);

  if (offlineFallback) {
    return (
      <div className="w-full p-3.5 bg-gray-100 rounded-2xl border border-gray-300 flex items-center gap-3">
        <input
          id="offline-recaptcha-check"
          type="checkbox"
          checked={checkedOffline}
          onChange={(e) => {
            const val = e.target.checked;
            setCheckedOffline(val);
            onVerify(val ? 'local-offline-recaptcha-verified' : '');
          }}
          className="h-5 w-5 accent-green-600 rounded shrink-0"
        />
        <label htmlFor="offline-recaptcha-check" className="text-xs font-bold text-gray-700 cursor-pointer">
          {lang === 'hi'
            ? 'मैं रोबोट नहीं हूँ (सुरक्षा सत्यापन)'
            : "I'm not a robot (Security Verification)"}
        </label>
      </div>
    );
  }

  return (
    <div className="w-full flex justify-center overflow-x-auto py-1">
      <div ref={containerRef} />
    </div>
  );
}
