import React, { useState, useEffect, useCallback } from 'react';
import LandingPage from './LandingPage';
import FarmerPortal from './FarmerPortal';
import AgentPortal from './AgentPortal';
import MasterAdminPortal from './MasterAdminPortal';
import { ensureSecurityHandshake, secureLogout } from './apiClient';

function LeafLogo({ className = 'w-16 h-16' }) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none" className={className}>
      <path d="M32 4C18 16 10 32 10 44C10 52 16 58 24 60C26 60.5 28 60.5 30 60" stroke="#0bb55e" strokeWidth="3" strokeLinecap="round" />
      <path d="M32 4C46 16 54 32 54 44C54 52 48 58 40 60C38 60.5 36 60.5 34 60" stroke="#0bb55e" strokeWidth="3" strokeLinecap="round" />
      <path d="M32 15C32 15 22 28 22 38C22 46 26.5 50 32 50C37.5 50 42 46 42 38C42 28 32 15 32 15Z" fill="#10b981" />
      <path d="M32 20V46" stroke="white" strokeWidth="2" strokeLinecap="round" />
      <path d="M32 30C34 28 38 28 38 28" stroke="white" strokeWidth="2" strokeLinecap="round" />
      <path d="M32 36C30 34 26 34 26 34" stroke="white" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}

export default function App() {
  const getBasePrefix = () => {
    const raw = window.location.pathname.toLowerCase();
    return raw === '/msp' || raw.startsWith('/msp/') ? '/msp' : '';
  };

  const getCleanPath = () => {
    const p = window.location.pathname
      .toLowerCase()
      .replace(/^\/msp(?=\/|$)/, '')
      .replace(/\/+$/, '');
    return p === '' ? '/' : p;
  };

  // Read unified language chosen once on the first gateway screen (/)
  const [lang] = useState(() => {
    try {
      const cookieMatch = document.cookie.match(/(?:^|;\s*)django_language=([a-zA-Z-]+)/);
      if (cookieMatch) {
        const code = cookieMatch[1].toLowerCase().startsWith('hi') ? 'hi' : 'en';
        localStorage.setItem('kisanseva_lang', code);
        return code;
      }
      const saved = (localStorage.getItem('kisanseva_lang') || 'en').toLowerCase();
      return saved.startsWith('hi') ? 'hi' : 'en';
    } catch {
      return 'en';
    }
  });

  const [currentPath, setCurrentPath] = useState(getCleanPath());
  const [showSplash, setShowSplash] = useState(true);
  const [splashOpacity, setSplashOpacity] = useState(1);

  // Active authenticated session state for unified top bar timer & logout
  const [activeSessionRole, setActiveSessionRole] = useState(null);
  const [timeLeftSec, setTimeLeftSec] = useState(900);
  const [logoutTrigger, setLogoutTrigger] = useState(0);

  // Sync HTML lang attribute, clean up any stale SW, and initiate AES-256-GCM security handshake
  useEffect(() => {
    document.documentElement.lang = lang;
    if ('serviceWorker' in navigator) {
      navigator.serviceWorker
        .getRegistrations()
        .then((regs) => regs.forEach((r) => r.unregister()))
        .catch(() => {});
    }
    ensureSecurityHandshake().catch(() => {});
  }, [lang]);

  // Animated Splash Screen (identical timing & style to FasalSetu base.html)
  useEffect(() => {
    let hasShown = false;
    try {
      hasShown = sessionStorage.getItem('has_shown_msp_splash') === 'true';
      if (!hasShown) sessionStorage.setItem('has_shown_msp_splash', 'true');
    } catch {}
    const delay = hasShown ? 250 : 850;
    const t1 = setTimeout(() => setSplashOpacity(0), delay);
    const t2 = setTimeout(() => setShowSplash(false), delay + 550);
    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
    };
  }, []);

  useEffect(() => {
    const handlePopState = () => setCurrentPath(getCleanPath());
    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, []);

  const handleGlobalLogout = useCallback(async () => {
    if (activeSessionRole) {
      await secureLogout(activeSessionRole);
    }
    setActiveSessionRole(null);
    setLogoutTrigger((n) => n + 1);
  }, [activeSessionRole]);

  // 15-minute inactivity countdown matching FasalSetu
  useEffect(() => {
    if (!activeSessionRole) return;
    setTimeLeftSec(900);
    const timer = setInterval(() => {
      setTimeLeftSec((prev) => {
        if (prev <= 1) {
          clearInterval(timer);
          handleGlobalLogout();
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(timer);
  }, [activeSessionRole, handleGlobalLogout]);

  const navigate = (path) => {
    const cleanSub = path.toLowerCase().replace(/^\/msp(?=\/|$)/, '').replace(/\/+$/, '') || '/';
    const prefix = getBasePrefix();
    const targetUrl = prefix ? (cleanSub === '/' ? '/msp/' : `${prefix}${cleanSub}`) : cleanSub;
    if (window.location.pathname !== targetUrl) {
      window.history.pushState({}, '', targetUrl);
      setCurrentPath(cleanSub);
      window.scrollTo(0, 0);
    }
  };

  const isHome = currentPath === '/' || currentPath === '/home';
  const isFarmer = currentPath.startsWith('/farmer');
  const isAgent = currentPath.startsWith('/agent') || currentPath.startsWith('/officer');
  const isAdmin = currentPath.startsWith('/admin') || currentPath.startsWith('/master-admin');

  const mins = Math.floor(timeLeftSec / 60);
  const secs = timeLeftSec % 60;
  const formattedTimer = `${mins}:${secs < 10 ? '0' : ''}${secs}`;

  return (
    <>
      {/* Animated Splash Screen matching FasalSetu */}
      {showSplash && (
        <div
          id="kisanseva-msp-splash-screen"
          className="fixed inset-0 z-[1000] flex flex-col items-center justify-center bg-[#0bb55e] transition-opacity duration-500"
          style={{ opacity: splashOpacity, pointerEvents: splashOpacity > 0 ? 'all' : 'none' }}
        >
          <div className="animate-pulse-scale flex flex-col items-center">
            <div className="w-24 h-24 bg-white rounded-3xl flex items-center justify-center shadow-2xl mb-6">
              <LeafLogo className="w-16 h-16 animate-sway" />
            </div>
            <h1 className="text-white text-4xl font-extrabold tracking-widest drop-shadow-md animate-fade-in-up">
              KisanSeva
            </h1>
            <p className="text-white text-xs opacity-90 font-semibold mt-2 tracking-wider">
              {lang === 'hi' ? 'भारतीय कृषि को सशक्त बनाना' : 'Securing Indian Agriculture'}
            </p>
          </div>
          <div className="w-48 h-1.5 bg-green-800 rounded-full mt-12 overflow-hidden relative">
            <div className="h-full bg-white rounded-full animate-loading-bar w-1/3 absolute left-0" />
          </div>
        </div>
      )}

      {/* Unified KisanSeva Shell (.bg-pattern with soft circles & rounded .white-card) */}
      <div className="bg-pattern w-full max-w-md mx-auto shadow-xl relative">
        <div className="circle c1" />
        <div className="circle c2" />
        <div className="circle c3" />
        <div className="circle c4" />
        <div className="circle c5" />
        <div className="circle c6" />
        <div className="circle c7" />

        {/* Clean Top Controls Bar (No duplicate language picker inside app) */}
        <div className="absolute top-4 right-4 z-30 flex items-center gap-2">
          {!activeSessionRole ? (
            <a
              href="/"
              className="bg-black/80 hover:bg-black text-white font-bold px-3.5 py-1.5 rounded-full shadow-md transition text-xs"
            >
              &larr; {lang === 'hi' ? 'ऐप बदलें' : 'Switch App'}
            </a>
          ) : (
            <>
              <div className="text-white font-bold bg-black/75 px-3 py-1.5 rounded-full text-xs shadow-md font-mono">
                {formattedTimer}
              </div>
              <button
                type="button"
                onClick={handleGlobalLogout}
                className="bg-red-500 hover:bg-red-600 text-white font-bold px-3.5 py-1.5 rounded-full shadow-md transition text-xs"
              >
                {lang === 'hi' ? 'लॉग आउट' : 'Logout'}
              </button>
            </>
          )}
        </div>

        {isHome && <LandingPage lang={lang} navigate={navigate} />}
        {isFarmer && (
          <FarmerPortal
            lang={lang}
            navigate={navigate}
            onAuthChange={(authed) => setActiveSessionRole(authed ? 'FARMER' : null)}
            logoutTrigger={logoutTrigger}
          />
        )}
        {isAgent && (
          <AgentPortal
            lang={lang}
            navigate={navigate}
            onAuthChange={(authed) => setActiveSessionRole(authed ? 'AGENT' : null)}
            logoutTrigger={logoutTrigger}
          />
        )}
        {isAdmin && (
          <MasterAdminPortal
            lang={lang}
            navigate={navigate}
            onAuthChange={(authed) => setActiveSessionRole(authed ? 'ADMIN' : null)}
            logoutTrigger={logoutTrigger}
          />
        )}
        {!isHome && !isFarmer && !isAgent && !isAdmin && (
          <LandingPage lang={lang} navigate={navigate} />
        )}
      </div>
    </>
  );
}
