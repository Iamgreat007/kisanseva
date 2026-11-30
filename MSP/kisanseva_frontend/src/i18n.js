/**
 * Unified JSON Translation Helper for KisanSeva MSP React SPA.
 *
 * Imports the EXACT SAME master `translations.json` used by the Django portals
 * (FasalSetu, DistributionSeva, ERP, App Selector, NewUreaBag), so adding or
 * editing any language updates the entire platform uniformly.
 */
import TRANSLATIONS from '../../../kisanseva/kisanseva/KisanSevaAPP/translations.json';

export function getSupportedLanguages() {
  return TRANSLATIONS.languages || { en: { label: 'EN', name: 'English' } };
}

export function normalizeLang(raw) {
  const supported = getSupportedLanguages();
  if (!raw) return 'en';
  const code = String(raw).trim().toLowerCase();
  if (supported[code]) return code;
  const short = code.split('-')[0].split('_')[0];
  if (supported[short]) return short;
  return 'en';
}

export function getInitialLang() {
  try {
    const cookieMatch = document.cookie.match(/(?:^|;\s*)django_language=([a-zA-Z_-]+)/);
    if (cookieMatch) {
      const code = normalizeLang(cookieMatch[1]);
      localStorage.setItem('kisanseva_lang', code);
      return code;
    }
    const saved = localStorage.getItem('kisanseva_lang');
    if (saved) return normalizeLang(saved);
  } catch {}
  return 'en';
}

export function t(lang, key, vars = null) {
  const active = normalizeLang(lang);
  const dict = TRANSLATIONS[active] || TRANSLATIONS.en || {};
  const fallback = TRANSLATIONS.en || {};
  let text = dict[key] ?? fallback[key] ?? key;
  if (vars && typeof text === 'string') {
    Object.entries(vars).forEach(([k, v]) => {
      text = text.replace(new RegExp(`\\{${k}\\}`, 'g'), String(v));
    });
  }
  return text;
}

export function tStatus(lang, statusCode) {
  if (!statusCode) return '';
  const code = String(statusCode).trim().toUpperCase();
  const key = `status.${code}`;
  const translated = t(lang, key);
  return translated === key ? statusCode : translated;
}

export function tCrop(lang, cropNameOrCode, cropHi = null) {
  const active = normalizeLang(lang);
  if (active === 'hi' && cropHi) return cropHi;
  if (!cropNameOrCode) return '';
  const raw = String(cropNameOrCode).trim();
  const byExact = t(active, `crop.${raw}`);
  if (byExact !== `crop.${raw}`) return byExact;
  const upper = raw.toUpperCase();
  const byUpper = t(active, `crop.${upper}`);
  if (byUpper !== `crop.${upper}`) return byUpper;
  return raw;
}

export function tUnit(lang, unitKey) {
  if (!unitKey) return '';
  const key = `unit.${unitKey}`;
  const translated = t(lang, key);
  return translated === key ? unitKey : translated;
}
