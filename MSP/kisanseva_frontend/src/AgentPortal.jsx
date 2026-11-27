import React, { useState, useEffect } from 'react';
import RecaptchaWidget from './RecaptchaWidget';
import { secureFetch, setAuthToken } from './apiClient';

function LeafBadge() {
  return (
    <div className="logo-box">
      <svg width="60" height="60" viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">
        <path d="M 50 90 C 50 90 20 60 20 30 C 20 15 35 10 50 25 C 65 10 80 15 80 30 C 80 60 50 90 50 90 Z" fill="#4d7c2f" />
        <path d="M 50 25 C 40 40 45 70 50 90 C 55 70 60 40 50 25 Z" fill="#e0f2fe" opacity="0.3" />
      </svg>
    </div>
  );
}

export default function AgentPortal({ lang, navigate, onAuthChange, logoutTrigger }) {
  const isHi = lang === 'hi';

  // Auth state
  const [officer, setOfficer] = useState(null);
  const [ssoIdInput, setSsoIdInput] = useState('');
  const [otpInput, setOtpInput] = useState('');
  const [recaptchaToken, setRecaptchaToken] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [statusMsg, setStatusMsg] = useState('');

  // Dashboard state
  const [centerData, setCenterData] = useState(null);
  const [activeTab, setActiveTab] = useState('queue');

  // Scan & Evaluation state
  const [tokenInput, setTokenInput] = useState('');
  const [scannedBooking, setScannedBooking] = useState(null);
  const [provisionalWeight, setProvisionalWeight] = useState('');
  const [finalWeight, setFinalWeight] = useState('');
  const [rejectionReason, setRejectionReason] = useState('');

  // Create Slot state
  const [slotDate, setSlotDate] = useState(new Date().toISOString().split('T')[0]);
  const [slotStart, setSlotStart] = useState('10:00');
  const [slotEnd, setSlotEnd] = useState('13:00');
  const [slotMaxFarmers, setSlotMaxFarmers] = useState(10);
  const [slotMaxWeight, setSlotMaxWeight] = useState(400);
  const [slotCrop, setSlotCrop] = useState('WHEAT');

  // Delay Broadcaster state
  const [delaySlotId, setDelaySlotId] = useState('');
  const [delayMinutes, setDelayMinutes] = useState(30);
  const [delayReason, setDelayReason] = useState('Weighbridge recalibration');

  useEffect(() => {
    if (logoutTrigger > 0) {
      setOfficer(null);
      setOtpInput('');
      setRecaptchaToken('');
    }
  }, [logoutTrigger]);

  const handleLogin = async (e) => {
    e.preventDefault();
    setError('');
    if (!recaptchaToken) {
      setError(isHi ? 'कृपया कैप्चा पूरा करें।' : 'Please complete the CAPTCHA.');
      return;
    }
    setLoading(true);
    try {
      const { ok, data } = await secureFetch('/api/agent/auth/login/', {
        method: 'POST',
        bodyObj: {
          sso_id: ssoIdInput.trim(),
          otp: otpInput.trim(),
          'g-recaptcha-response': recaptchaToken,
        },
      });
      if (!ok) throw new Error(data.error || 'Agent login failed');
      setAuthToken('AGENT', data.token);
      setOfficer(data.officer);
      onAuthChange(true);
      await loadDashboard(data.officer.center_id);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const loadDashboard = async (centerId) => {
    const cid = centerId || officer?.center_id || '';
    const { ok, data } = await secureFetch(`/api/agent/dashboard/?center_id=${cid}`, { role: 'AGENT' });
    if (ok) {
      setCenterData(data);
      if (data.today_slots && data.today_slots.length > 0 && !delaySlotId) {
        setDelaySlotId(String(data.today_slots[0].id));
      }
    }
  };

  const handleSwitchCenter = async (centerId) => {
    const sel = officer?.available_centers?.find((c) => c.id === parseInt(centerId, 10));
    if (!sel) return;
    setOfficer({ ...officer, center_id: sel.id, center_name: sel.name });
    await loadDashboard(sel.id);
  };

  const handleScanToken = async (e) => {
    e.preventDefault();
    if (!tokenInput.trim()) return;
    setLoading(true);
    setError('');
    setStatusMsg('');
    try {
      const { ok, data } = await secureFetch('/api/agent/verify/scan/', {
        method: 'POST',
        role: 'AGENT',
        bodyObj: { token_or_ref: tokenInput.trim() },
      });
      if (!ok) throw new Error(data.message || data.error || 'Token validation failed');
      setScannedBooking(data.booking);
      setProvisionalWeight(data.booking.declared_weight);
      setFinalWeight(data.booking.declared_weight);
      setStatusMsg(data.message);
      await loadDashboard(officer.center_id);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleEvaluate = async (decision) => {
    if (!scannedBooking) return;
    setLoading(true);
    setError('');
    try {
      const { ok, data } = await secureFetch('/api/agent/verify/evaluate/', {
        method: 'POST',
        role: 'AGENT',
        bodyObj: {
          booking_ref: scannedBooking.reference_id,
          decision,
          provisional_weight: provisionalWeight,
          rejection_reason: rejectionReason,
        },
      });
      if (!ok) throw new Error(data.error || 'Evaluation failed');
      setScannedBooking(data.booking);
      setStatusMsg(data.message);
      await loadDashboard(officer.center_id);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleCompleteProcurement = async () => {
    if (!scannedBooking) return;
    setLoading(true);
    setError('');
    try {
      const { ok, data } = await secureFetch('/api/agent/procurement/complete/', {
        method: 'POST',
        role: 'AGENT',
        bodyObj: {
          booking_ref: scannedBooking.reference_id,
          final_weight: finalWeight,
        },
      });
      if (!ok) throw new Error(data.error || 'Procurement failed');
      setScannedBooking(data.booking);
      setStatusMsg(`${data.message} (${data.payment?.dbt_reference || ''})`);
      await loadDashboard(officer.center_id);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleCreateSlot = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    setStatusMsg('');
    try {
      const { ok, data } = await secureFetch('/api/agent/slots/create/', {
        method: 'POST',
        role: 'AGENT',
        bodyObj: {
          center_id: officer.center_id,
          crop_code: slotCrop,
          date: slotDate,
          start_time: slotStart,
          end_time: slotEnd,
          max_farmers: slotMaxFarmers,
          max_weight: slotMaxWeight,
        },
      });
      if (!ok) throw new Error(data.error || 'Slot creation failed');
      setStatusMsg(isHi ? 'नया स्लॉट सफलतापूर्वक बनाया गया।' : 'Slot created successfully.');
      await loadDashboard(officer.center_id);
      setActiveTab('queue');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleBroadcastDelay = async (e) => {
    e.preventDefault();
    if (!delaySlotId) return;
    setLoading(true);
    setError('');
    try {
      const { ok, data } = await secureFetch('/api/agent/delay/broadcast/', {
        method: 'POST',
        role: 'AGENT',
        bodyObj: {
          slot_id: parseInt(delaySlotId, 10),
          delay_minutes: parseInt(delayMinutes, 10),
          reason: delayReason,
        },
      });
      if (!ok) throw new Error(data.error || 'Delay broadcast failed');
      setStatusMsg(data.message);
      await loadDashboard(officer.center_id);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  // --- LOGIN SCREEN (Identical layout to DistributionSeva agent/login.html) ---
  if (!officer) {
    return (
      <>
        <LeafBadge />
        <div className="white-card w-full rounded-t-[50px] bg-white flex flex-col items-center flex-grow pt-10 px-6 relative" style={{ marginTop: '220px' }}>
          <div className="w-full max-w-md mx-auto flex flex-col items-center">
            <h1 className="text-3xl font-black text-gray-900 leading-tight">{isHi ? 'अधिकारी' : 'Agent'}</h1>
            <h1 className="text-3xl font-black text-gray-900 leading-tight">{isHi ? 'लॉगिन' : 'Login'}</h1>
            <p className="text-gray-500 mt-2 mb-6 text-sm">
              {isHi ? 'SSOID के साथ साइन इन करें।' : 'Sign in with SSOID.'}
            </p>

            {error && (
              <div role="alert" aria-live="polite" className="w-full mb-4 p-3 rounded-xl bg-red-50 text-red-600 text-xs font-bold text-center">
                {error}
              </div>
            )}

            <form className="w-full" onSubmit={handleLogin}>
              <label htmlFor="msp-agent-sso" className="block text-xs text-gray-500 font-bold uppercase tracking-wider ml-2">
                SSOID
              </label>
              <input
                id="msp-agent-sso"
                type="text"
                value={ssoIdInput}
                onChange={(e) => setSsoIdInput(e.target.value)}
                placeholder="rajendra.sso"
                autoComplete="username"
                autoCorrect="off"
                autoCapitalize="none"
                spellCheck={false}
                className="input-grey mt-2 mb-4 font-mono"
                required
              />

              <label htmlFor="msp-agent-otp" className="block text-xs text-gray-500 font-bold uppercase tracking-wider ml-2">
                {isHi ? 'ओटीपी दर्ज करें' : 'ENTER OTP'}
              </label>
              <p id="msp-agent-otp-hint" className="text-xs text-gray-400 ml-2 mt-1">
                {isHi ? 'परीक्षण के लिए 123456 का उपयोग करें' : 'Use 123456 for test'}
              </p>
              <input
                id="msp-agent-otp"
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                pattern="\d{6}"
                maxLength={6}
                aria-describedby="msp-agent-otp-hint"
                value={otpInput}
                onChange={(e) => setOtpInput(e.target.value)}
                placeholder="123456"
                className="input-grey mt-2 mb-5 text-center tracking-widest font-mono"
                required
              />

              <div className="mb-5">
                <RecaptchaWidget lang={lang} onVerify={setRecaptchaToken} />
              </div>

              <button type="submit" disabled={loading} className="btn-black mt-2 mb-6">
                {loading ? '...' : isHi ? 'लॉग इन' : 'Log in'}
              </button>
            </form>

            <button
              type="button"
              onClick={() => navigate('/')}
              className="text-xs text-gray-500 hover:text-black font-semibold mt-2"
            >
              &larr; {isHi ? 'पोर्टल चयन पर वापस जाएँ' : 'Back to Portal Selection'}
            </button>
          </div>
        </div>
      </>
    );
  }

  // --- AUTHENTICATED OFFICER DASHBOARD ---
  const totalProcured = (centerData?.crop_procurement_totals || []).reduce(
    (sum, c) => sum + parseFloat(c.total_quintals || 0),
    0
  );

  return (
    <>
      <div className="absolute top-12 left-6 right-32 z-20">
        <h1 className="text-2xl font-black text-black leading-tight">
          {isHi ? 'अधिकारी डैशबोर्ड' : 'Agent Dashboard'}
        </h1>
        <p className="text-xs font-bold text-gray-900 mt-0.5 truncate">
          {centerData?.center?.name || officer.center_name} ({officer.sso_id})
        </p>
      </div>

      <div className="white-card w-full rounded-t-[50px] bg-white flex flex-col flex-grow pt-7 px-5 relative" style={{ marginTop: '145px' }}>
        {officer.available_centers && officer.available_centers.length > 1 && (
          <div className="w-full mb-4">
            <select
              value={officer.center_id}
              onChange={(e) => handleSwitchCenter(e.target.value)}
              className="input-grey text-xs font-bold"
            >
              {officer.available_centers.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} ({c.code})
                </option>
              ))}
            </select>
          </div>
        )}

        {/* KPI Cards */}
        <div className="grid grid-cols-3 gap-2 w-full mb-5 text-center">
          <div className="bg-gray-100 rounded-2xl p-3">
            <p className="text-[10px] font-bold uppercase text-gray-500">{isHi ? 'कुल खरीद' : 'Procured'}</p>
            <p className="text-lg font-black text-gray-900">{totalProcured.toFixed(1)} Q</p>
          </div>
          <div className="bg-green-100 rounded-2xl p-3">
            <p className="text-[10px] font-bold uppercase text-green-700">{isHi ? 'कतार' : 'Queue'}</p>
            <p className="text-lg font-black text-green-900">{centerData?.total_queue_count || 0}</p>
          </div>
          <div className="bg-blue-50 rounded-2xl p-3">
            <p className="text-[10px] font-bold uppercase text-blue-700">{isHi ? 'स्लॉट' : 'Slots'}</p>
            <p className="text-lg font-black text-blue-900">{centerData?.today_slots?.length || 0}</p>
          </div>
        </div>

        {/* 4 Tabs */}
        <div className="grid grid-cols-4 gap-1.5 w-full bg-gray-100 p-1 rounded-2xl mb-5 text-xs font-bold">
          {[
            { id: 'queue', label: isHi ? 'कतार' : 'Queue' },
            { id: 'scan', label: isHi ? 'क्यूआर' : 'Verify QR' },
            { id: 'create', label: isHi ? 'नया स्लॉट' : 'New Slot' },
            { id: 'delay', label: isHi ? 'विलंब' : 'Delay' },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => {
                setActiveTab(tab.id);
                setError('');
                setStatusMsg('');
              }}
              className={`py-2 px-1 rounded-xl transition ${
                activeTab === tab.id ? 'bg-gray-900 text-white shadow-sm' : 'text-gray-600'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {error && (
          <div role="alert" className="w-full mb-4 p-3 rounded-xl bg-red-50 text-red-700 text-xs font-bold text-center">
            {error}
          </div>
        )}
        {statusMsg && (
          <div role="status" className="w-full mb-4 p-3 rounded-xl bg-green-50 text-green-800 text-xs font-bold text-center">
            {statusMsg}
          </div>
        )}

        {/* TAB: QUEUE & SLOTS */}
        {activeTab === 'queue' && (
          <div className="w-full space-y-4 pb-6">
            <div>
              <h3 className="text-xs font-bold uppercase text-gray-500 mb-2">
                {isHi ? 'आज के स्लॉट' : "Today's Slots"}
              </h3>
              {(centerData?.today_slots || []).length === 0 ? (
                <p className="text-xs text-gray-500">{isHi ? 'कोई सक्रिय स्लॉट नहीं।' : 'No slots today.'}</p>
              ) : (
                (centerData?.today_slots || []).map((s) => (
                  <div key={s.id} className="p-3.5 bg-gray-50 rounded-2xl border border-gray-200 mb-2 flex justify-between items-center text-xs">
                    <div>
                      <p className="font-bold text-gray-900">{s.crop_name} &bull; {s.start_time?.slice(0, 5)}-{s.end_time?.slice(0, 5)}</p>
                      <p className="text-gray-500">{s.booked_farmers}/{s.max_farmers} F &bull; {s.booked_weight}/{s.max_weight} Q</p>
                    </div>
                    <span className="px-2 py-0.5 rounded-full bg-green-100 text-green-800 font-bold text-[10px]">
                      {s.status}
                    </span>
                  </div>
                ))
              )}
            </div>

            <div>
              <h3 className="text-xs font-bold uppercase text-gray-500 mb-2">
                {isHi ? 'लाइव किसान कतार' : 'Live Farmer Queue'}
              </h3>
              {(centerData?.live_queue || []).length === 0 ? (
                <p className="text-xs text-gray-500">{isHi ? 'कतार खाली है।' : 'Queue is empty.'}</p>
              ) : (
                (centerData?.live_queue || []).map((q) => (
                  <div key={q.reference_id} className="p-3 bg-white rounded-xl border border-gray-200 mb-2 flex justify-between items-center text-xs">
                    <div>
                      <p className="font-bold text-gray-900">{q.farmer_name}</p>
                      <p className="font-mono text-gray-500">{q.reference_id} &bull; {q.declared_weight} Q</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setTokenInput(q.reference_id);
                        setActiveTab('scan');
                      }}
                      className="px-3 py-1.5 bg-gray-900 text-white font-bold rounded-lg text-[11px]"
                    >
                      {isHi ? 'जांचें' : 'Inspect'}
                    </button>
                  </div>
                ))
              )}
            </div>
          </div>
        )}

        {/* TAB: VERIFY QR & COMPLETE PROCUREMENT */}
        {activeTab === 'scan' && (
          <div className="w-full space-y-4 pb-6">
            <form onSubmit={handleScanToken} className="space-y-3">
              <label htmlFor="agent-token-input" className="block text-xs font-bold text-gray-700">
                {isHi ? 'बुकिंग संदर्भ आईडी / QR टोकन दर्ज करें' : 'Enter Reference ID / QR Token'}
              </label>
              <input
                id="agent-token-input"
                type="text"
                value={tokenInput}
                onChange={(e) => setTokenInput(e.target.value)}
                placeholder="KS-2026-..."
                className="input-grey font-mono text-sm"
                required
              />
              <button type="submit" disabled={loading} className="btn-black mt-0 py-3.5 text-sm">
                {isHi ? 'सत्यापित करें व चेक-इन करें' : 'Verify & Check In'}
              </button>
            </form>

            {scannedBooking && (
              <div className="p-4 bg-green-50 border border-green-200 rounded-2xl space-y-3 text-xs">
                <p className="font-black text-green-900 text-sm">
                  {scannedBooking.reference_id} ({scannedBooking.status})
                </p>
                <p><strong>{isHi ? 'किसान:' : 'Farmer:'}</strong> {scannedBooking.farmer?.full_name}</p>
                <p><strong>{isHi ? 'फसल:' : 'Crop:'}</strong> {scannedBooking.crop_name} ({scannedBooking.declared_weight} Q)</p>

                {['CHECKED_IN', 'CONFIRMED', 'VERIFICATION'].includes(scannedBooking.status) && (
                  <div className="space-y-2 pt-2 border-t border-green-200">
                    <input
                      type="number"
                      step="0.5"
                      value={provisionalWeight}
                      onChange={(e) => setProvisionalWeight(e.target.value)}
                      placeholder="Provisional Weight (Q)"
                      className="input-grey text-xs"
                    />
                    <input
                      type="text"
                      value={rejectionReason}
                      onChange={(e) => setRejectionReason(e.target.value)}
                      placeholder={isHi ? 'अस्वीकृति कारण (यदि लागू हो)' : 'Rejection reason (if rejecting)'}
                      className="input-grey text-xs"
                    />
                    <div className="grid grid-cols-2 gap-2">
                      <button type="button" onClick={() => handleEvaluate('APPROVED')} className="py-2.5 bg-green-600 text-white font-bold rounded-xl">
                        {isHi ? 'स्वीकृत करें' : 'Approve'}
                      </button>
                      <button type="button" onClick={() => handleEvaluate('REJECTED')} className="py-2.5 bg-red-500 text-white font-bold rounded-xl">
                        {isHi ? 'अस्वीकार करें' : 'Reject'}
                      </button>
                    </div>
                  </div>
                )}

                {scannedBooking.status === 'ACCEPTED' && (
                  <div className="space-y-2 pt-2 border-t border-green-200">
                    <label className="block font-bold text-gray-700">
                      {isHi ? 'अंतिम धर्मकांटा वजन (क्विंटल)' : 'Final Weighbridge Weight (Q)'}
                    </label>
                    <input
                      type="number"
                      step="0.5"
                      value={finalWeight}
                      onChange={(e) => setFinalWeight(e.target.value)}
                      className="input-grey text-xs"
                    />
                    <button type="button" onClick={handleCompleteProcurement} className="btn-black mt-0 py-3 text-xs">
                      {isHi ? 'खरीद पूर्ण करें व DBT भेजें' : 'Complete Procurement & Push DBT'}
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* TAB: CREATE SLOT */}
        {activeTab === 'create' && (
          <form onSubmit={handleCreateSlot} className="w-full space-y-3 pb-6">
            <div>
              <label className="block text-xs font-bold text-gray-700 mb-1">{isHi ? 'फसल' : 'Crop'}</label>
              <select value={slotCrop} onChange={(e) => setSlotCrop(e.target.value)} className="input-grey text-sm">
                <option value="WHEAT">Wheat (गेहूं)</option>
                <option value="MUSTARD">Mustard (सरसों)</option>
                <option value="GRAM">Gram (चना)</option>
                <option value="BAJRA">Bajra (बाजरा)</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold text-gray-700 mb-1">{isHi ? 'तारीख' : 'Date'}</label>
              <input type="date" value={slotDate} onChange={(e) => setSlotDate(e.target.value)} className="input-grey text-sm" required />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs font-bold text-gray-700 mb-1">{isHi ? 'प्रारंभ समय' : 'Start'}</label>
                <input type="time" value={slotStart} onChange={(e) => setSlotStart(e.target.value)} className="input-grey text-sm" required />
              </div>
              <div>
                <label className="block text-xs font-bold text-gray-700 mb-1">{isHi ? 'समाप्ति समय' : 'End'}</label>
                <input type="time" value={slotEnd} onChange={(e) => setSlotEnd(e.target.value)} className="input-grey text-sm" required />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs font-bold text-gray-700 mb-1">{isHi ? 'अधिकतम किसान' : 'Max Farmers'}</label>
                <input type="number" min="1" value={slotMaxFarmers} onChange={(e) => setSlotMaxFarmers(e.target.value)} className="input-grey text-sm" required />
              </div>
              <div>
                <label className="block text-xs font-bold text-gray-700 mb-1">{isHi ? 'अधिकतम वजन (Q)' : 'Max Weight (Q)'}</label>
                <input type="number" min="1" value={slotMaxWeight} onChange={(e) => setSlotMaxWeight(e.target.value)} className="input-grey text-sm" required />
              </div>
            </div>
            <button type="submit" disabled={loading} className="btn-green mt-2">
              {isHi ? 'स्लॉट बनाएँ' : 'Create Slot'}
            </button>
          </form>
        )}

        {/* TAB: DELAY BROADCAST */}
        {activeTab === 'delay' && (
          <form onSubmit={handleBroadcastDelay} className="w-full space-y-3 pb-6">
            <div>
              <label className="block text-xs font-bold text-gray-700 mb-1">{isHi ? 'स्लॉट चुनें' : 'Select Slot'}</label>
              <select value={delaySlotId} onChange={(e) => setDelaySlotId(e.target.value)} className="input-grey text-sm" required>
                {(centerData?.today_slots || []).map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.crop_name} ({s.start_time?.slice(0, 5)}-{s.end_time?.slice(0, 5)})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold text-gray-700 mb-1">{isHi ? 'विलंब (मिनट)' : 'Delay (Minutes)'}</label>
              <input type="number" min="5" max="360" value={delayMinutes} onChange={(e) => setDelayMinutes(e.target.value)} className="input-grey text-sm" required />
            </div>
            <div>
              <label className="block text-xs font-bold text-gray-700 mb-1">{isHi ? 'कारण' : 'Reason'}</label>
              <input type="text" value={delayReason} onChange={(e) => setDelayReason(e.target.value)} className="input-grey text-sm" required />
            </div>
            <button type="submit" disabled={loading} className="btn-black mt-2">
              {isHi ? 'विलंब सूचना प्रसारित करें' : 'Broadcast Delay'}
            </button>
          </form>
        )}
      </div>
    </>
  );
}
