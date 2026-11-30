import React, { useState, useEffect } from 'react';
import RecaptchaWidget from './RecaptchaWidget';
import { secureFetch, setAuthToken } from './apiClient';
import { t, tUnit } from './i18n';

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

export default function MasterAdminPortal({ lang, navigate, onAuthChange, logoutTrigger }) {
  const tr = (key, vars) => t(lang, key, vars);
  const qUnit = tUnit(lang, 'Q');

  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [adminUser, setAdminUser] = useState('');
  const [usernameInput, setUsernameInput] = useState('');
  const [passwordInput, setPasswordInput] = useState('');
  const [recaptchaToken, setRecaptchaToken] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [statusMsg, setStatusMsg] = useState('');

  const [activeTab, setActiveTab] = useState('overview');
  const [dashboardData, setDashboardData] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [farmer360, setFarmer360] = useState(null);
  const [centersList, setCentersList] = useState([]);
  const [reviewQueue, setReviewQueue] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [blacklistedDevices, setBlacklistedDevices] = useState([]);

  useEffect(() => {
    if (logoutTrigger > 0) {
      setIsAuthenticated(false);
      setAdminUser('');
      setPasswordInput('');
      setRecaptchaToken('');
    }
  }, [logoutTrigger]);

  const handleAdminLogin = async (e) => {
    e.preventDefault();
    setError('');
    if (!recaptchaToken) {
      setError(tr('msp.farmer.captchaRequired'));
      return;
    }
    setLoading(true);
    try {
      const { ok, data } = await secureFetch('/api/admin/auth/login/', {
        method: 'POST',
        bodyObj: {
          username: usernameInput.trim(),
          password: passwordInput,
          'g-recaptcha-response': recaptchaToken,
        },
      });
      if (!ok) throw new Error(data.error || tr('msp.farmer.loginFailed'));
      setAuthToken('ADMIN', data.token);
      setAdminUser(data.username);
      setPasswordInput('');
      setIsAuthenticated(true);
      onAuthChange(true);
      await loadOverview();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const loadOverview = async () => {
    const [dashRes, centersRes, reviewsRes, auditRes, blRes] = await Promise.all([
      secureFetch('/api/admin/dashboard/', { role: 'ADMIN' }),
      secureFetch('/api/admin/centers/', { role: 'ADMIN' }),
      secureFetch('/api/admin/manual-review/', { role: 'ADMIN' }),
      secureFetch('/api/admin/audit-log/', { role: 'ADMIN' }),
      secureFetch('/api/admin/blacklist/', { role: 'ADMIN' }),
    ]);
    if (dashRes.ok) setDashboardData(dashRes.data);
    if (centersRes.ok) setCentersList(Array.isArray(centersRes.data) ? centersRes.data : []);
    if (reviewsRes.ok) setReviewQueue(Array.isArray(reviewsRes.data) ? reviewsRes.data : []);
    if (auditRes.ok) setAuditLogs(Array.isArray(auditRes.data) ? auditRes.data : []);
    if (blRes.ok) setBlacklistedDevices(Array.isArray(blRes.data?.blacklisted_devices) ? blRes.data.blacklisted_devices : []);
  };

  const handleClearBlacklist = async (deviceId, ipAddress) => {
    setError('');
    setStatusMsg('');
    const { ok, data } = await secureFetch(`/api/admin/blacklist/${deviceId}/clear/`, {
      method: 'POST',
      role: 'ADMIN',
      bodyObj: { ip_address: ipAddress },
    });
    if (!ok) {
      setError(data.error || 'Failed to clear blacklisted IP');
    } else {
      setStatusMsg(data.message || `Unblocked IP ${ipAddress}`);
      await loadOverview();
    }
  };

  const handleSearchFarmer = async (e) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    setError('');
    setFarmer360(null);
    const { ok, data } = await secureFetch(
      `/api/admin/farmers/search/?q=${encodeURIComponent(searchQuery.trim())}`,
      { role: 'ADMIN' }
    );
    if (!ok) {
      setError(data.error || 'Farmer not found');
    } else {
      setFarmer360(data);
    }
  };

  const handleResolveReview = async (reviewId, action) => {
    setError('');
    const { ok, data } = await secureFetch(`/api/admin/manual-review/${reviewId}/resolve/`, {
      method: 'POST',
      role: 'ADMIN',
      bodyObj: { action, bigha_override: 25, admin_notes: 'Reviewed by Directorate Admin.' },
    });
    if (!ok) {
      setError(data.error || 'Failed to resolve review');
    } else {
      setStatusMsg(data.message);
      await loadOverview();
    }
  };

  if (!isAuthenticated) {
    return (
      <>
        <LeafBadge />
        <div className="white-card w-full rounded-t-[50px] bg-white flex flex-col items-center flex-grow pt-10 px-6 relative" style={{ marginTop: '220px' }}>
          <div className="w-full max-w-md mx-auto flex flex-col items-center">
            <h1 className="text-3xl font-black text-gray-900 leading-tight">{tr('msp.admin.title')}</h1>
            <p className="text-gray-500 mt-2 mb-6 text-sm">{tr('msp.admin.signInSub')}</p>

            {error && (
              <div role="alert" aria-live="polite" className="w-full mb-4 p-3 rounded-xl bg-red-50 text-red-600 text-xs font-bold text-center">
                {error}
              </div>
            )}

            <form className="w-full" onSubmit={handleAdminLogin}>
              <label htmlFor="msp-admin-user" className="block text-xs text-gray-500 font-bold uppercase tracking-wider ml-2">
                {tr('msp.admin.usernameLabel')}
              </label>
              <input
                id="msp-admin-user"
                type="text"
                value={usernameInput}
                onChange={(e) => setUsernameInput(e.target.value)}
                placeholder="admin.directorate"
                autoComplete="username"
                autoCorrect="off"
                autoCapitalize="none"
                spellCheck={false}
                className="input-grey mt-2 mb-4 font-mono"
                required
              />

              <label htmlFor="msp-admin-pass" className="block text-xs text-gray-500 font-bold uppercase tracking-wider ml-2">
                {tr('msp.admin.passwordLabel')}
              </label>
              <input
                id="msp-admin-pass"
                type="password"
                value={passwordInput}
                onChange={(e) => setPasswordInput(e.target.value)}
                autoComplete="current-password"
                className="input-grey mt-2 mb-5"
                required
              />

              <div className="mb-5">
                <RecaptchaWidget lang={lang} onVerify={setRecaptchaToken} />
              </div>

              <button type="submit" disabled={loading} className="btn-black mt-2 mb-6">
                {loading ? '...' : tr('msp.agent.loginBtn')}
              </button>
            </form>

            <button
              type="button"
              onClick={() => navigate('/')}
              className="text-xs text-gray-500 hover:text-black font-semibold mt-2"
            >
              &larr; {tr('msp.farmer.backPortal')}
            </button>
          </div>
        </div>
      </>
    );
  }

  return (
    <>
      <div className="absolute top-12 left-6 right-32 z-20">
        <h1 className="text-2xl font-black text-black leading-tight">{tr('msp.admin.erpTitle')}</h1>
        <p className="text-xs font-bold text-gray-900 mt-0.5">{adminUser}</p>
      </div>

      <div className="white-card w-full rounded-t-[50px] bg-white flex flex-col flex-grow pt-7 px-5 relative" style={{ marginTop: '145px' }}>
        <div className="grid grid-cols-5 gap-1 w-full bg-gray-100 p-1 rounded-2xl mb-5 text-[11px] font-bold">
          {[
            { id: 'overview', label: tr('msp.admin.tabOverview') },
            { id: 'search', label: tr('msp.admin.tabSearch') },
            { id: 'centers', label: tr('msp.admin.tabCenters') },
            { id: 'reviews', label: tr('msp.admin.tabReviews') },
            { id: 'blacklist', label: `${tr('msp.admin.tabBlacklist')} (${blacklistedDevices.length})` },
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

        {activeTab === 'overview' && (
          <div className="w-full space-y-4 pb-6">
            <div className="grid grid-cols-2 gap-3 text-center">
              <div className="bg-gray-100 rounded-2xl p-3.5">
                <p className="text-[11px] font-bold uppercase text-gray-500">{tr('msp.admin.kpiCenters')}</p>
                <p className="text-2xl font-black text-gray-900">{dashboardData?.total_centers || 0}</p>
              </div>
              <div className="bg-green-100 rounded-2xl p-3.5">
                <p className="text-[11px] font-bold uppercase text-green-700">{tr('msp.admin.kpiFarmers')}</p>
                <p className="text-2xl font-black text-green-900">{dashboardData?.total_farmers || 0}</p>
              </div>
              <div className="bg-blue-50 rounded-2xl p-3.5">
                <p className="text-[11px] font-bold uppercase text-blue-700">{tr('msp.admin.kpiProcured')}</p>
                <p className="text-xl font-black text-blue-900">{dashboardData?.total_procured_quintals || 0} {qUnit}</p>
              </div>
              <div className="bg-amber-50 rounded-2xl p-3.5">
                <p className="text-[11px] font-bold uppercase text-amber-700">{tr('msp.admin.kpiDbt')}</p>
                <p className="text-lg font-black text-amber-900">
                  ₹{Number(dashboardData?.total_payout_inr || 0).toLocaleString('en-IN')}
                </p>
              </div>
            </div>

            <div className="bg-gray-50 rounded-2xl p-4 border border-gray-200">
              <p className="text-xs font-bold text-gray-700 mb-2">{tr('msp.admin.recentAudit')}</p>
              <div className="space-y-1.5 max-h-48 overflow-y-auto text-[11px]">
                {auditLogs.slice(0, 12).map((log) => (
                  <div key={log.id} className="p-2 bg-white rounded-lg border border-gray-200 flex justify-between">
                    <span className="font-bold text-gray-800">{log.action}</span>
                    <span className="font-mono text-gray-500">{log.actor_id}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {activeTab === 'search' && (
          <div className="w-full space-y-4 pb-6">
            <form onSubmit={handleSearchFarmer} className="flex gap-2">
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="99990000001"
                className="input-grey flex-1 font-mono text-sm"
                required
              />
              <button type="submit" className="bg-gray-900 text-white px-4 rounded-2xl font-bold text-xs">
                {tr('msp.admin.searchBtn')}
              </button>
            </form>

            {farmer360 && (
              <div className="p-4 bg-gray-50 rounded-2xl border border-gray-200 text-xs space-y-2">
                <p className="font-black text-sm text-gray-900">{farmer360.farmer?.full_name}</p>
                <p>
                  <strong>{tUnit(lang, 'ID')}:</strong> {farmer360.farmer?.farmer_id} &bull;{' '}
                  <strong>{tUnit(lang, 'Janaadhaar')}:</strong> {farmer360.family_group_id}
                </p>
                <p>
                  <strong>{tUnit(lang, 'Land')}:</strong> {farmer360.farmer?.land_bigha} {tUnit(lang, 'Bigha')}
                </p>
                <p className="font-bold pt-2">
                  {tUnit(lang, 'FamilyMembers')}: {farmer360.family_members?.length || 0}
                </p>
                {(farmer360.family_members || []).map((m) => (
                  <div key={m.farmer_id} className="p-2 bg-white rounded-lg border border-gray-200 flex justify-between">
                    <span>{m.full_name}</span>
                    <span className="font-mono">{m.land_bigha} {tUnit(lang, 'Bigha')}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {activeTab === 'centers' && (
          <div className="w-full space-y-2 pb-6 max-h-96 overflow-y-auto">
            {centersList.map((c) => (
              <div key={c.id} className="p-3 bg-gray-50 rounded-xl border border-gray-200 flex justify-between items-center text-xs">
                <div>
                  <p className="font-bold text-gray-900">{c.name}</p>
                  <p className="text-gray-500">{c.branch_name} &bull; {c.total_slots} {tUnit(lang, 'slots')}</p>
                </div>
                <span className="font-mono font-bold text-green-700">{c.utilization_pct}%</span>
              </div>
            ))}
          </div>
        )}

        {activeTab === 'reviews' && (
          <div className="w-full space-y-3 pb-6">
            {reviewQueue.length === 0 ? (
              <p className="text-center text-xs text-gray-500 py-6">{tr('msp.admin.noReviews')}</p>
            ) : (
              reviewQueue.map((r) => (
                <div key={r.id} className="p-3.5 bg-gray-50 rounded-2xl border border-gray-200 text-xs space-y-2">
                  <p className="font-bold text-gray-900">{r.farmer_name} ({r.farmer_id})</p>
                  <p className="text-gray-600">{r.reason}</p>
                  <div className="grid grid-cols-2 gap-2">
                    <button type="button" onClick={() => handleResolveReview(r.id, 'APPROVE')} className="py-2 bg-green-600 text-white font-bold rounded-xl">
                      {tr('msp.agent.approve')}
                    </button>
                    <button type="button" onClick={() => handleResolveReview(r.id, 'REJECT')} className="py-2 bg-red-500 text-white font-bold rounded-xl">
                      {tr('msp.agent.reject')}
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {activeTab === 'blacklist' && (
          <div className="w-full space-y-3 pb-6">
            <div className="flex justify-between items-center">
              <p className="text-xs font-bold text-gray-700">{tr('msp.admin.blacklistedTitle')}</p>
              <button
                type="button"
                onClick={loadOverview}
                className="text-[11px] font-bold bg-gray-100 hover:bg-gray-200 px-3 py-1 rounded-full text-gray-700"
              >
                {tr('msp.admin.refresh')}
              </button>
            </div>
            {blacklistedDevices.length === 0 ? (
              <p className="text-center text-xs text-gray-500 py-6">{tr('msp.admin.noBlacklisted')}</p>
            ) : (
              blacklistedDevices.map((d) => (
                <div key={d.id} className="p-3.5 bg-red-50 rounded-2xl border border-red-200 text-xs space-y-2">
                  <div className="flex justify-between items-center gap-2">
                    <span className="font-mono font-black text-red-900">{d.ip_address}</span>
                    <button
                      type="button"
                      onClick={() => handleClearBlacklist(d.id, d.ip_address)}
                      className="px-3 py-1.5 bg-green-600 hover:bg-green-700 text-white font-bold rounded-xl transition"
                    >
                      {tr('msp.admin.unblockIp')}
                    </button>
                  </div>
                  <p className="text-gray-700 font-semibold">{d.reason}</p>
                  <p className="text-[10px] font-mono text-gray-500 truncate">{tUnit(lang, 'Device')}: {d.device_id}</p>
                </div>
              ))
            )}
          </div>
        )}
      </div>
    </>
  );
}
