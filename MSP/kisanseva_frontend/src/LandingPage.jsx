import React from 'react';

export default function LandingPage({ lang, navigate }) {
  const isHi = lang === 'hi';

  return (
    <>
      <div className="absolute top-12 left-6 right-28 z-20">
        <h1 className="text-3xl font-black text-black leading-tight">
          {isHi ? 'स्वागत है' : 'Welcome'}
        </h1>
        <p className="text-xs font-bold text-gray-900 mt-1">
          {isHi ? 'किसान सेवा एमएसपी पोर्टल' : 'KisanSeva MSP Portal'}
        </p>
      </div>

      <div className="white-card w-full rounded-t-[50px] bg-white flex flex-col flex-grow pt-8 px-6 relative" style={{ marginTop: '145px' }}>
        <div className="w-full max-w-md mx-auto">
          <a
            href="/"
            className="text-gray-500 hover:text-black mb-6 font-bold text-sm inline-flex items-center gap-2 transition"
          >
            &larr; {isHi ? 'ऐप बदलें' : 'Switch App'}
          </a>

          <h2 className="text-2xl font-bold text-gray-800 mb-6 text-center">
            {isHi ? 'पोर्टल चुनें' : 'Choose Portal'}
          </h2>

          <div className="w-full space-y-4">
            <button
              type="button"
              onClick={() => navigate('/farmer')}
              className="btn-black block text-center shadow-lg mt-0"
            >
              {isHi ? 'किसान पोर्टल (MSP)' : 'MSP Farmer Portal'}
            </button>

            <button
              type="button"
              onClick={() => navigate('/agent')}
              className="btn-green block text-center shadow-lg mt-0"
            >
              {isHi ? 'खरीद केंद्र अधिकारी (PACS)' : 'PACS Center Officer'}
            </button>

            <button
              type="button"
              onClick={() => navigate('/admin')}
              className="bg-teal-700 hover:bg-teal-800 text-white rounded-2xl w-full py-4 font-bold text-base text-center shadow-lg block transition"
            >
              {isHi ? 'मास्टर एडमिन (MSP ERP)' : 'Master Admin (MSP ERP)'}
            </button>
          </div>
        </div>
      </div>
    </>
  );
}
