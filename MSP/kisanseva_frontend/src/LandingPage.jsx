import React from 'react';
import { t } from './i18n';

export default function LandingPage({ lang, navigate }) {
  return (
    <>
      <div className="absolute top-12 left-6 right-28 z-20">
        <h1 className="text-3xl font-black text-black leading-tight">
          {t(lang, 'msp.welcome')}
        </h1>
        <p className="text-xs font-bold text-gray-900 mt-1">
          {t(lang, 'msp.portalTitle')}
        </p>
      </div>

      <div className="white-card w-full rounded-t-[50px] bg-white flex flex-col flex-grow pt-8 px-6 relative" style={{ marginTop: '145px' }}>
        <div className="w-full max-w-md mx-auto">
          <a
            href="/"
            className="text-gray-500 hover:text-black mb-6 font-bold text-sm inline-flex items-center gap-2 transition"
          >
            &larr; {t(lang, 'msp.switchApp')}
          </a>

          <h2 className="text-2xl font-bold text-gray-800 mb-6 text-center">
            {t(lang, 'msp.choosePortal')}
          </h2>

          <div className="w-full space-y-4">
            <button
              type="button"
              onClick={() => navigate('/farmer')}
              className="btn-black block text-center shadow-lg mt-0"
            >
              {t(lang, 'msp.farmerPortalBtn')}
            </button>

            <button
              type="button"
              onClick={() => navigate('/agent')}
              className="btn-green block text-center shadow-lg mt-0"
            >
              {t(lang, 'msp.officerPortalBtn')}
            </button>

            <button
              type="button"
              onClick={() => navigate('/admin')}
              className="bg-teal-700 hover:bg-teal-800 text-white rounded-2xl w-full py-4 font-bold text-base text-center shadow-lg block transition"
            >
              {t(lang, 'msp.adminPortalBtn')}
            </button>
          </div>
        </div>
      </div>
    </>
  );
}
