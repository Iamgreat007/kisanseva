import React, { useState, useEffect, useRef } from 'react';
import { QRCodeSVG } from 'qrcode.react';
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

export default function FarmerPortal({ lang, navigate, onAuthChange, logoutTrigger }) {
  const isHi = lang === 'hi';

  // Auth state
  const [farmer, setFarmer] = useState(null);
  const [farmerIdInput, setFarmerIdInput] = useState('');
  const [consentChecked, setConsentChecked] = useState(false);
  const [recaptchaToken, setRecaptchaToken] = useState('');
  const [otpSent, setOtpSent] = useState(false);
  const [otpInput, setOtpInput] = useState('');
  const [maskedMobile, setMaskedMobile] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const otpAbortRef = useRef(null);

  // Dashboard & Booking state
  const [activeTab, setActiveTab] = useState('book');
  const [dashboardData, setDashboardData] = useState(null);
  const [crops, setCrops] = useState([]);
  const [selectedCrop, setSelectedCrop] = useState(null);
  const [centers, setCenters] = useState([]);
  const [selectedCenter, setSelectedCenter] = useState(null);
  const [slots, setSlots] = useState([]);
  const [selectedSlot, setSelectedSlot] = useState(null);
  const [declaredWeight, setDeclaredWeight] = useState(20);
  const [heldBooking, setHeldBooking] = useState(null);
  const [confirmedBooking, setConfirmedBooking] = useState(null);
  const [bookingsList, setBookingsList] = useState([]);
  const [paymentsList, setPaymentsList] = useState([]);
  const [farmDetails, setFarmDetails] = useState(null);
  const [statusMsg, setStatusMsg] = useState('');

  // Representative linking state
  const [showAddRep, setShowAddRep] = useState(false);
  const [targetFarmerId, setTargetFarmerId] = useState('');
  const [repLinkPending, setRepLinkPending] = useState(null);
  const [repOtp, setRepOtp] = useState('');

  useEffect(() => {
    if (logoutTrigger > 0) {
      setFarmer(null);
      setOtpSent(false);
      setOtpInput('');
      setRecaptchaToken('');
    }
  }, [logoutTrigger]);

  // Progressive enhancement: WebOTP API with AbortController when OTP step mounts
  useEffect(() => {
    if (!otpSent || !('OTPCredential' in window)) return;
    const ac = new AbortController();
    otpAbortRef.current = ac;
    navigator.credentials
      .get({ otp: { transport: ['sms'] }, signal: ac.signal })
      .then((otp) => {
        if (otp && otp.code) setOtpInput(otp.code);
      })
      .catch(() => {});
    return () => ac.abort();
  }, [otpSent]);

  const t = isHi
    ? {
        farmer: 'किसान',
        login: 'लॉगिन',
        signInSub: 'जारी रखने के लिए साइन इन करें।',
        kisanIdLabel: 'किसान आईडी (11-अंकीय संख्या)',
        consent: 'मैं एमएसपी खरीद सेवाओं के लिए अपने जनआधार/एग्रीस्टैक डेटा को साझा करने की सहमति देता हूँ।',
        next: 'आगे बढ़ें',
        enterOtp: 'ओटीपी दर्ज करें',
        otpHint: 'परीक्षण के लिए 123456 का उपयोग करें',
        verifyOtp: 'ओटीपी सत्यापित करें',
        changeId: 'किसान आईडी बदलें',
        backPortal: 'पोर्टल चयन पर वापस जाएँ',
        welcomeBack: 'वापसी पर स्वागत है!',
        tabBook: 'स्लॉट बुक करें',
        tabBookings: 'मेरी बुकिंग',
        tabPayments: 'डीबीटी भुगतान',
        tabFarm: 'खेत व परिवार',
        selectCrop: 'चरण 1: फसल चुनें',
        selectCenter: 'चरण 2: निकटतम खरीद केंद्र चुनें',
        selectSlot: 'चरण 3: समय स्लॉट चुनें',
        weightLabel: 'अनुमानित उपज वजन (क्विंटल)',
        holdBtn: 'स्लॉट आरक्षित करें (10 मिनट)',
        confirmBtn: 'पुष्टि करें व QR पास प्राप्त करें',
        cancelHold: 'रद्द करें',
        noCenters: 'इस फसल के लिए अभी कोई सक्रिय स्लॉट उपलब्ध नहीं है।',
        familyAlert: 'जनआधार पारिवारिक संयुक्त सीमा लागू है',
        eligible: 'पात्र कोटा:',
        addRep: 'प्रतिनिधि (परिवार सदस्य) जोड़ें',
        sendRepOtp: 'ओटीपी भेजें',
        verifyRepOtp: 'प्रतिनिधि सत्यापित करें',
        noBookings: 'आपकी कोई बुकिंग नहीं है।',
        noPayments: 'अभी कोई डीबीटी भुगतान रिकॉर्ड नहीं है।',
      }
    : {
        farmer: 'Farmer',
        login: 'Login',
        signInSub: 'Sign in to continue.',
        kisanIdLabel: 'KISAN ID (11-DIGIT NUMBER)',
        consent: 'I consent to share my Janaadhaar / AgriStack land records with KisanSeva for MSP procurement.',
        next: 'NEXT',
        enterOtp: 'ENTER OTP',
        otpHint: 'Use 123456 for test',
        verifyOtp: 'Verify OTP',
        changeId: 'Change KISAN ID?',
        backPortal: 'Back to Portal Selection',
        welcomeBack: 'Welcome Back!',
        tabBook: 'Book Slot',
        tabBookings: 'Bookings',
        tabPayments: 'Payments',
        tabFarm: 'Farm',
        selectCrop: 'Step 1: Select Crop',
        selectCenter: 'Step 2: Select Nearest Center',
        selectSlot: 'Step 3: Select Time Slot',
        weightLabel: 'Declared Produce Weight (Quintals)',
        holdBtn: 'Hold Slot (10 min)',
        confirmBtn: 'Confirm & Generate QR Pass',
        cancelHold: 'Cancel',
        noCenters: 'No open slots currently available for this crop.',
        familyAlert: 'Janaadhaar household shared quota active',
        eligible: 'Eligible Quota:',
        addRep: 'Link Family Representative',
        sendRepOtp: 'Send OTP',
        verifyRepOtp: 'Verify Representative',
        noBookings: 'You have no bookings yet.',
        noPayments: 'No DBT payment records yet.',
      };

  const handleSendOtp = async (e) => {
    e.preventDefault();
    setError('');
    if (!recaptchaToken) {
      setError(isHi ? 'कृपया कैप्चा पूरा करें।' : 'Please complete the CAPTCHA.');
      return;
    }
    setLoading(true);
    try {
      const { ok, data } = await secureFetch('/api/farmer/auth/login/', {
        method: 'POST',
        bodyObj: {
          farmer_id: farmerIdInput.trim(),
          'g-recaptcha-response': recaptchaToken,
        },
      });
      if (!ok) throw new Error(data.error || 'Login failed');
      setMaskedMobile(data.mobile_masked || '');
      setOtpSent(true);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOtp = async (e) => {
    e.preventDefault();
    if (otpAbortRef.current) otpAbortRef.current.abort();
    setError('');
    setLoading(true);
    try {
      const { ok, data } = await secureFetch('/api/farmer/auth/verify-otp/', {
        method: 'POST',
        bodyObj: {
          farmer_id: farmerIdInput.trim(),
          otp: otpInput.trim(),
        },
      });
      if (!ok) throw new Error(data.error || 'OTP verification failed');
      setAuthToken('FARMER', data.token);
      setFarmer(data.farmer);
      onAuthChange(true);
      await loadDashboard(data.farmer.farmer_id);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const loadDashboard = async (fid) => {
    const [dashRes, cropsRes, bookRes, payRes, farmRes] = await Promise.all([
      secureFetch(`/api/farmer/dashboard/?farmer_id=${encodeURIComponent(fid)}`, { role: 'FARMER' }),
      secureFetch(`/api/farmer/crops/?farmer_id=${encodeURIComponent(fid)}`, { role: 'FARMER' }),
      secureFetch(`/api/farmer/bookings/?farmer_id=${encodeURIComponent(fid)}`, { role: 'FARMER' }),
      secureFetch(`/api/farmer/payments/?farmer_id=${encodeURIComponent(fid)}`, { role: 'FARMER' }),
      secureFetch(`/api/farmer/farm-details/?farmer_id=${encodeURIComponent(fid)}`, { role: 'FARMER' }),
    ]);
    if (dashRes.ok) setDashboardData(dashRes.data);
    if (bookRes.ok) setBookingsList(Array.isArray(bookRes.data) ? bookRes.data : []);
    if (payRes.ok) setPaymentsList(Array.isArray(payRes.data) ? payRes.data : []);
    if (farmRes.ok) setFarmDetails(farmRes.data);
    if (cropsRes.ok && Array.isArray(cropsRes.data)) {
      setCrops(cropsRes.data);
      if (cropsRes.data.length > 0) {
        await handleSelectCrop(cropsRes.data[0], fid);
      }
    }
  };

  const handleSelectCrop = async (crop, fidOverride) => {
    const fid = fidOverride || farmer?.farmer_id;
    setSelectedCrop(crop);
    setSelectedCenter(null);
    setSelectedSlot(null);
    setHeldBooking(null);
    if (crop.eligibility && crop.eligibility.binding_quantity > 0) {
      setDeclaredWeight(Math.min(20, crop.eligibility.binding_quantity));
    }
    const { ok, data } = await secureFetch(
      `/api/farmer/centers/?farmer_id=${encodeURIComponent(fid)}&crop_code=${encodeURIComponent(crop.crop_code)}`,
      { role: 'FARMER' }
    );
    if (ok && Array.isArray(data)) {
      setCenters(data);
      if (data.length > 0) {
        await handleSelectCenter(data[0], crop.crop_code);
      } else {
        setSlots([]);
      }
    }
  };

  const handleSelectCenter = async (center, cropCodeOverride) => {
    setSelectedCenter(center);
    setSelectedSlot(null);
    setHeldBooking(null);
    const code = cropCodeOverride || selectedCrop?.crop_code;
    const { ok, data } = await secureFetch(
      `/api/farmer/slots/?center_id=${center.id}&crop_code=${encodeURIComponent(code)}`,
      { role: 'FARMER' }
    );
    if (ok && Array.isArray(data)) {
      setSlots(data);
      const firstOpen = data.find((s) => s.status === 'OPEN' && !s.is_full);
      if (firstOpen) setSelectedSlot(firstOpen);
    }
  };

  const handleHoldSlot = async () => {
    if (!selectedSlot) return;
    setLoading(true);
    setError('');
    setStatusMsg('');
    try {
      const { ok, data } = await secureFetch('/api/farmer/bookings/hold/', {
        method: 'POST',
        role: 'FARMER',
        bodyObj: {
          farmer_id: farmer.farmer_id,
          slot_id: selectedSlot.id,
          declared_weight: declaredWeight,
        },
      });
      if (!ok) throw new Error(data.error || 'Could not hold slot');
      setHeldBooking(data.booking);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleConfirmBooking = async () => {
    if (!heldBooking) return;
    setLoading(true);
    setError('');
    try {
      const idempotencyKey = `idemp-${heldBooking.reference_id}-${Date.now()}`;
      const { ok, data } = await secureFetch('/api/farmer/bookings/confirm/', {
        method: 'POST',
        role: 'FARMER',
        bodyObj: {
          farmer_id: farmer.farmer_id,
          booking_ref: heldBooking.reference_id,
          idempotency_key: idempotencyKey,
        },
      });
      if (!ok) throw new Error(data.error || 'Confirmation failed');
      setConfirmedBooking(data.booking);
      setHeldBooking(null);
      setStatusMsg(isHi ? 'बुकिंग की पुष्टि हो गई!' : 'Booking confirmed!');
      await loadDashboard(farmer.farmer_id);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleCancelBooking = async (refId) => {
    setError('');
    setLoading(true);
    try {
      const { ok, data } = await secureFetch('/api/farmer/bookings/cancel/', {
        method: 'POST',
        role: 'FARMER',
        bodyObj: { farmer_id: farmer.farmer_id, booking_ref: refId },
      });
      if (!ok) throw new Error(data.error || 'Cancellation failed');
      setHeldBooking(null);
      if (confirmedBooking?.reference_id === refId) setConfirmedBooking(null);
      setStatusMsg(isHi ? 'बुकिंग रद्द कर दी गई।' : 'Booking cancelled.');
      await loadDashboard(farmer.farmer_id);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleAdvancePayment = async (paymentId) => {
    setLoading(true);
    setError('');
    try {
      const { ok, data } = await secureFetch(`/api/farmer/payment/${paymentId}/advance/`, {
        method: 'POST',
        role: 'FARMER',
        bodyObj: {},
      });
      if (!ok) throw new Error(data.error || 'Failed to update payment');
      setStatusMsg(data.message || 'Payment updated.');
      await loadDashboard(farmer.farmer_id);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleInitiateAddRep = async (e) => {
    e.preventDefault();
    setError('');
    try {
      const { ok, data } = await secureFetch('/api/farmer/representatives/add/', {
        method: 'POST',
        role: 'FARMER',
        bodyObj: {
          responsible_farmer_id: farmer.farmer_id,
          linked_farmer_id: targetFarmerId.trim(),
        },
      });
      if (!ok) throw new Error(data.error || 'Failed to add representative');
      setRepLinkPending(data);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleVerifyRepOtp = async (e) => {
    e.preventDefault();
    setError('');
    try {
      const { ok, data } = await secureFetch('/api/farmer/representatives/verify/', {
        method: 'POST',
        role: 'FARMER',
        bodyObj: { link_id: repLinkPending.link_id, otp: repOtp.trim() },
      });
      if (!ok) throw new Error(data.error || 'Verification failed');
      setShowAddRep(false);
      setRepLinkPending(null);
      setTargetFarmerId('');
      setRepOtp('');
      setStatusMsg(data.message || 'Representative linked.');
      await loadDashboard(farmer.farmer_id);
    } catch (err) {
      setError(err.message);
    }
  };

  // --- LOGIN / OTP SCREEN (Identical layout to FasalSetu fasalsetu/login.html & otp.html) ---
  if (!farmer) {
    return (
      <>
        <LeafBadge />
        <div className="white-card w-full rounded-t-[50px] bg-white flex flex-col items-center flex-grow pt-10 px-6 relative" style={{ marginTop: '220px' }}>
          <div className="w-full max-w-md mx-auto flex flex-col items-center">
            <h1 className="text-3xl font-black text-gray-900 leading-tight">{t.farmer}</h1>
            <h1 className="text-3xl font-black text-gray-900 leading-tight">{t.login}</h1>
            <p className="text-gray-500 mt-2 mb-6 text-sm">{t.signInSub}</p>

            {error && (
              <div role="alert" aria-live="polite" className="w-full mb-4 p-3 rounded-xl bg-red-50 text-red-600 text-xs font-bold text-center">
                {error}
              </div>
            )}

            {!otpSent ? (
              <form className="w-full" onSubmit={handleSendOtp}>
                <label htmlFor="msp-farmer-id" className="block text-xs text-gray-500 font-bold uppercase tracking-wider ml-2">
                  {t.kisanIdLabel}
                </label>
                <input
                  id="msp-farmer-id"
                  type="text"
                  value={farmerIdInput}
                  onChange={(e) => setFarmerIdInput(e.target.value)}
                  placeholder="99990000001"
                  autoComplete="username"
                  autoCorrect="off"
                  autoCapitalize="none"
                  spellCheck={false}
                  className="input-grey mt-2 mb-4 font-mono"
                  required
                />

                <div className="flex items-start mt-2 mb-5 px-1">
                  <input
                    id="msp-farmer-consent"
                    type="checkbox"
                    checked={consentChecked}
                    onChange={(e) => setConsentChecked(e.target.checked)}
                    className="mt-1 mr-3 h-5 w-5 accent-green-600 rounded shrink-0"
                    required
                  />
                  <label htmlFor="msp-farmer-consent" className="text-xs text-gray-500 leading-tight cursor-pointer">
                    {t.consent}
                  </label>
                </div>

                <div className="mb-5">
                  <RecaptchaWidget lang={lang} onVerify={setRecaptchaToken} />
                </div>

                <button type="submit" disabled={loading} className="btn-black mt-2 mb-6">
                  {loading ? '...' : t.next}
                </button>
              </form>
            ) : (
              <form className="w-full" onSubmit={handleVerifyOtp}>
                {maskedMobile && (
                  <p className="text-xs text-green-700 bg-green-50 p-2.5 rounded-xl text-center font-semibold mb-4">
                    OTP &rarr; {maskedMobile}
                  </p>
                )}
                <label htmlFor="msp-farmer-otp" className="block text-xs text-gray-500 font-bold uppercase tracking-wider ml-2">
                  {t.enterOtp}
                </label>
                <p id="msp-farmer-otp-hint" className="text-xs text-gray-400 ml-2 mt-1">
                  {t.otpHint}
                </p>
                <input
                  id="msp-farmer-otp"
                  type="text"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  pattern="\d{6}"
                  maxLength={6}
                  aria-describedby="msp-farmer-otp-hint"
                  value={otpInput}
                  onChange={(e) => setOtpInput(e.target.value)}
                  placeholder="123456"
                  className="input-grey mt-2 mb-6 text-center tracking-widest font-mono"
                  required
                  autoFocus
                />
                <button type="submit" disabled={loading} className="btn-black mt-2 mb-4">
                  {loading ? '...' : t.verifyOtp}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setOtpSent(false);
                    setError('');
                  }}
                  className="w-full text-xs text-gray-500 hover:text-black font-semibold py-2"
                >
                  &larr; {t.changeId}
                </button>
              </form>
            )}

            <button
              type="button"
              onClick={() => navigate('/')}
              className="text-xs text-gray-500 hover:text-black font-semibold mt-3"
            >
              &larr; {t.backPortal}
            </button>
          </div>
        </div>
      </>
    );
  }

  // --- AUTHENTICATED MSP FARMER DASHBOARD (Unified KisanSeva Shell) ---
  return (
    <>
      <div className="absolute top-12 left-6 right-32 z-20">
        <h1 className="text-2xl font-black text-black leading-tight">{t.welcomeBack}</h1>
        <p className="text-sm font-bold text-gray-900 mt-0.5 truncate">{farmer.full_name}</p>
        <p className="text-xs font-mono text-green-950">ID: {farmer.farmer_id}</p>
      </div>

      <div className="white-card w-full rounded-t-[50px] bg-white flex flex-col flex-grow pt-7 px-5 relative" style={{ marginTop: '145px' }}>
        <div className="w-20 h-1 bg-black rounded-full mb-5" />

        {/* Clean 4-Tab Bar */}
        <div className="grid grid-cols-4 gap-1.5 w-full bg-gray-100 p-1 rounded-2xl mb-5 text-xs font-bold">
          {[
            { id: 'book', label: t.tabBook },
            { id: 'bookings', label: t.tabBookings },
            { id: 'payments', label: t.tabPayments },
            { id: 'farm', label: t.tabFarm },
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
                activeTab === tab.id ? 'bg-gray-900 text-white shadow-sm' : 'text-gray-600 hover:text-black'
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

        {/* TAB 1: BOOK SLOT */}
        {activeTab === 'book' && (
          <div className="w-full space-y-4 pb-6">
            {confirmedBooking && (
              <div className="bg-green-50 border-2 border-green-200 rounded-2xl p-5 text-center space-y-3">
                <p className="text-sm font-black text-green-800">
                  {isHi ? 'बुकिंग पुष्टि QR पास' : 'Confirmed QR Token Pass'}
                </p>
                <div className="bg-white p-3 rounded-xl inline-block border-2 border-gray-900">
                  <QRCodeSVG value={confirmedBooking.qr_token || confirmedBooking.reference_id} size={140} />
                </div>
                <p className="font-mono font-black text-lg text-gray-900">{confirmedBooking.reference_id}</p>
                <p className="text-xs text-gray-600">
                  {confirmedBooking.center_name} &bull; {confirmedBooking.slot_date} ({confirmedBooking.slot_start})
                </p>
              </div>
            )}

            {heldBooking ? (
              <div className="bg-yellow-50 border border-yellow-300 rounded-2xl p-5 space-y-3">
                <p className="text-sm font-black text-yellow-900">
                  {isHi ? 'स्लॉट 10 मिनट के लिए आरक्षित है!' : 'Slot Held for 10 Minutes!'}
                </p>
                <p className="text-xs text-gray-700">
                  <strong>{heldBooking.crop_name}</strong> &bull; {heldBooking.declared_weight} Q &bull; {heldBooking.center_name}
                </p>
                <div className="flex gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => handleCancelBooking(heldBooking.reference_id)}
                    className="flex-1 py-3 bg-gray-200 text-gray-800 font-bold rounded-xl text-xs"
                  >
                    {t.cancelHold}
                  </button>
                  <button
                    type="button"
                    disabled={loading}
                    onClick={handleConfirmBooking}
                    className="flex-1 py-3 bg-green-600 text-white font-bold rounded-xl text-xs"
                  >
                    {t.confirmBtn}
                  </button>
                </div>
              </div>
            ) : (
              <>
                <div className="bg-gray-50 rounded-2xl p-4 border border-gray-200">
                  <p className="text-xs font-bold text-gray-700 mb-3">{t.selectCrop}</p>
                  <div className="grid grid-cols-2 gap-2">
                    {crops.map((c) => {
                      const active = selectedCrop?.crop_code === c.crop_code;
                      return (
                        <button
                          key={c.crop_code}
                          type="button"
                          onClick={() => handleSelectCrop(c)}
                          className={`p-3 rounded-xl border text-left transition ${
                            active ? 'bg-gray-900 text-white border-gray-900' : 'bg-white text-gray-800 border-gray-200'
                          }`}
                        >
                          <p className="font-bold text-sm">{isHi && c.name_hi ? c.name_hi : c.name}</p>
                          <p className={`text-[11px] mt-0.5 ${active ? 'text-green-300' : 'text-green-700'}`}>
                            ₹{c.msp_rate}/Q &bull; {c.eligibility?.binding_quantity ?? 0} Q
                          </p>
                        </button>
                      );
                    })}
                  </div>
                  {selectedCrop?.eligibility?.family_limit_applies && (
                    <p className="text-[11px] font-bold text-amber-800 bg-amber-50 p-2 rounded-lg mt-3">
                      {t.familyAlert} ({t.eligible} {selectedCrop.eligibility.binding_quantity} Q)
                    </p>
                  )}
                </div>

                <div className="bg-gray-50 rounded-2xl p-4 border border-gray-200">
                  <p className="text-xs font-bold text-gray-700 mb-3">{t.selectCenter}</p>
                  {centers.length === 0 ? (
                    <p className="text-xs text-gray-500">{t.noCenters}</p>
                  ) : (
                    <div className="space-y-2 max-h-48 overflow-y-auto">
                      {centers.map((c) => (
                        <button
                          key={c.id}
                          type="button"
                          onClick={() => handleSelectCenter(c)}
                          className={`w-full p-3 rounded-xl border text-left flex justify-between items-center transition ${
                            selectedCenter?.id === c.id
                              ? 'bg-green-600 text-white border-green-600'
                              : 'bg-white text-gray-800 border-gray-200'
                          }`}
                        >
                          <div>
                            <p className="font-bold text-xs">{c.name}</p>
                            <p className={`text-[11px] ${selectedCenter?.id === c.id ? 'text-green-100' : 'text-gray-500'}`}>
                              {c.branch_name} &bull; {c.distance_km} km
                            </p>
                          </div>
                          <span className="text-[11px] font-bold">{c.open_slots_count} slots</span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>

                {slots.length > 0 && (
                  <div className="bg-gray-50 rounded-2xl p-4 border border-gray-200 space-y-3">
                    <p className="text-xs font-bold text-gray-700">{t.selectSlot}</p>
                    <div className="grid grid-cols-2 gap-2">
                      {slots.map((s) => {
                        const disabled = s.is_full || s.status !== 'OPEN';
                        const active = selectedSlot?.id === s.id;
                        return (
                          <button
                            key={s.id}
                            type="button"
                            disabled={disabled}
                            onClick={() => setSelectedSlot(s)}
                            className={`p-2.5 rounded-xl border text-left text-xs transition ${
                              disabled
                                ? 'bg-gray-200 text-gray-400 cursor-not-allowed'
                                : active
                                ? 'bg-gray-900 text-white border-gray-900'
                                : 'bg-white text-gray-800 border-gray-200'
                            }`}
                          >
                            <p className="font-bold">{s.date}</p>
                            <p className="text-[11px]">{s.start_time?.slice(0, 5)} - {s.end_time?.slice(0, 5)}</p>
                            <p className="text-[10px] mt-1">{s.remaining_farmers} F / {s.remaining_weight} Q</p>
                          </button>
                        );
                      })}
                    </div>

                    <div>
                      <label htmlFor="msp-weight" className="block text-xs font-bold text-gray-700 mb-1">
                        {t.weightLabel}
                      </label>
                      <input
                        id="msp-weight"
                        type="number"
                        min="1"
                        max={selectedCrop?.eligibility?.binding_quantity || 150}
                        step="0.5"
                        value={declaredWeight}
                        onChange={(e) => setDeclaredWeight(e.target.value)}
                        className="input-grey"
                      />
                    </div>

                    <button
                      type="button"
                      disabled={loading || !selectedSlot}
                      onClick={handleHoldSlot}
                      className="btn-green mt-2"
                    >
                      {loading ? '...' : t.holdBtn}
                    </button>
                  </div>
                )}
              </>
            )}
          </div>
        )}

        {/* TAB 2: MY BOOKINGS */}
        {activeTab === 'bookings' && (
          <div className="w-full space-y-3 pb-6">
            {bookingsList.length === 0 ? (
              <p className="text-center text-xs text-gray-500 py-8">{t.noBookings}</p>
            ) : (
              bookingsList.map((b) => (
                <div key={b.id} className="p-4 bg-gray-50 rounded-2xl border border-gray-200 space-y-2">
                  <div className="flex justify-between items-start">
                    <div>
                      <p className="font-black text-sm text-gray-900">{b.crop_name} ({b.declared_weight} Q)</p>
                      <p className="text-xs text-gray-600">{b.center_name}</p>
                      <p className="text-[11px] text-gray-500">{b.slot_date} &bull; {b.slot_start?.slice(0, 5)}</p>
                    </div>
                    <span className="px-2.5 py-1 rounded-full bg-green-100 text-green-800 text-[10px] font-bold">
                      {b.status}
                    </span>
                  </div>
                  <p className="text-xs font-mono text-gray-700">Ref: {b.reference_id}</p>
                  {b.status === 'CONFIRMED' && b.qr_token && (
                    <div className="pt-2 flex justify-center">
                      <div className="p-2 bg-white border border-gray-300 rounded-xl">
                        <QRCodeSVG value={b.qr_token} size={110} />
                      </div>
                    </div>
                  )}
                  {(b.status === 'HELD' || b.status === 'CONFIRMED') && (
                    <button
                      type="button"
                      onClick={() => handleCancelBooking(b.reference_id)}
                      className="w-full py-2 bg-red-500 text-white font-bold rounded-xl text-xs"
                    >
                      {t.cancelHold}
                    </button>
                  )}
                </div>
              ))
            )}
          </div>
        )}

        {/* TAB 3: DBT PAYMENTS */}
        {activeTab === 'payments' && (
          <div className="w-full space-y-3 pb-6">
            {paymentsList.length === 0 ? (
              <p className="text-center text-xs text-gray-500 py-8">{t.noPayments}</p>
            ) : (
              paymentsList.map((p) => (
                <div key={p.id} className="p-4 bg-gray-50 rounded-2xl border border-gray-200 space-y-2">
                  <div className="flex justify-between items-center">
                    <p className="font-black text-base text-green-800">₹{Number(p.amount).toLocaleString('en-IN')}</p>
                    <span className="px-2.5 py-1 rounded-full bg-blue-100 text-blue-800 text-[10px] font-bold">
                      {p.status}
                    </span>
                  </div>
                  <p className="text-xs text-gray-700">{p.crop_name} ({p.accepted_weight} Q) &bull; {p.center_name}</p>
                  <p className="text-[11px] font-mono text-gray-500">DBT: {p.dbt_reference}</p>
                  {p.status !== 'PAID' && (
                    <button
                      type="button"
                      disabled={loading}
                      onClick={() => handleAdvancePayment(p.id)}
                      className="w-full py-2 bg-gray-900 text-white font-bold rounded-xl text-xs"
                    >
                      {isHi ? 'अगले भुगतान चरण पर अपडेट करें' : 'Advance DBT Status (Demo)'}
                    </button>
                  )}
                </div>
              ))
            )}
          </div>
        )}

        {/* TAB 4: FARM & FAMILY REPRESENTATIVES */}
        {activeTab === 'farm' && (
          <div className="w-full space-y-4 pb-6">
            <div className="p-4 bg-gray-50 rounded-2xl border border-gray-200 text-xs space-y-1.5">
              <p className="font-bold text-gray-900 text-sm">{farmer.full_name}</p>
              <p><strong>Janaadhaar:</strong> {farmer.family_group?.janaadhaar_no || '—'}</p>
              <p><strong>{isHi ? 'भूमि क्षेत्रफल' : 'Land Area'}:</strong> {farmer.land_bigha} {isHi ? 'बीघा' : 'Bigha'}</p>
              <p><strong>GSS:</strong> {farmer.assigned_gss_area || farmer.branch_area || '—'}</p>
            </div>

            <div className="p-4 bg-gray-50 rounded-2xl border border-gray-200 space-y-2">
              <p className="font-bold text-xs text-gray-700">{isHi ? 'अधिकृत प्रतिनिधि' : 'Authorized Representatives'}</p>
              {(farmDetails?.linked_representatives || []).map((r) => (
                <div key={r.farmer_id} className="p-2.5 bg-white rounded-xl border border-gray-200 text-xs flex justify-between">
                  <span className="font-bold">{r.full_name}</span>
                  <span className="font-mono text-gray-500">{r.farmer_id}</span>
                </div>
              ))}

              {!showAddRep ? (
                <button type="button" onClick={() => setShowAddRep(true)} className="btn-black py-3 text-xs mt-2">
                  + {t.addRep}
                </button>
              ) : !repLinkPending ? (
                <form onSubmit={handleInitiateAddRep} className="space-y-2 pt-2">
                  <input
                    type="text"
                    value={targetFarmerId}
                    onChange={(e) => setTargetFarmerId(e.target.value)}
                    placeholder="Farmer ID (e.g. 99990000002)"
                    className="input-grey text-sm font-mono"
                    required
                  />
                  <button type="submit" className="btn-green py-3 text-xs mt-0">{t.sendRepOtp}</button>
                </form>
              ) : (
                <form onSubmit={handleVerifyRepOtp} className="space-y-2 pt-2">
                  <p className="text-xs text-green-700">{repLinkPending.message}</p>
                  <input
                    type="text"
                    inputMode="numeric"
                    autoComplete="one-time-code"
                    maxLength={6}
                    value={repOtp}
                    onChange={(e) => setRepOtp(e.target.value)}
                    placeholder="123456"
                    className="input-grey text-center font-mono"
                    required
                  />
                  <button type="submit" className="btn-black py-3 text-xs mt-0">{t.verifyRepOtp}</button>
                </form>
              )}
            </div>
          </div>
        )}
      </div>
    </>
  );
}
