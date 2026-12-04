import { useEffect } from 'react';
import { useLocation } from 'react-router-dom';

export const SITE_URL = 'https://gorebhattahavyakahostel.pages.dev';
export const DEFAULT_OG_IMAGE = `${SITE_URL}/og-image.png`;

const DEFAULT_META = {
  title: 'Gorebhatta Havyaka Hostel (GBH) | Student Hostel in Vidyaranyapura, Bengaluru',
  description:
    'Official portal of Gorebhatta Havyaka Hostel (GBH / Gorebhatt Student Hostel), associated with Shri Akhila Havyaka Mahasabha in Havyakanagara, Chikkabettahalli, Vidyaranyapura, Bengaluru – 560097.',
  robots: 'index, follow',
  canonical: `${SITE_URL}/`,
};

const ROUTE_META = {
  '/': DEFAULT_META,
  '/login': {
    title: 'Sign In | Gorebhatta Havyaka Hostel (GBH)',
    description:
      'Member sign-in for Gorebhatta Havyaka Hostel (GBH), Havyakanagara, Chikkabettahalli, Vidyaranyapura, Bengaluru.',
    robots: 'noindex, follow',
    canonical: `${SITE_URL}/`,
  },
  '/activate': {
    title: 'Activate Student Account | Gorebhatta Havyaka Hostel (GBH)',
    description: 'Student account activation portal for Gorebhatta Havyaka Hostel (GBH).',
    robots: 'noindex, nofollow',
    canonical: `${SITE_URL}/activate`,
  },
  '/forgot-password': {
    title: 'Reset Student Password | Gorebhatta Havyaka Hostel (GBH)',
    description: 'Password recovery for Gorebhatta Havyaka Hostel (GBH) students.',
    robots: 'noindex, nofollow',
    canonical: `${SITE_URL}/forgot-password`,
  },
  '/mess-recovery': {
    title: 'Mess Representative Password Recovery | Gorebhatta Havyaka Hostel (GBH)',
    description: 'Dual-OTP password recovery for Gorebhatta Havyaka Hostel (GBH) mess representatives.',
    robots: 'noindex, nofollow',
    canonical: `${SITE_URL}/mess-recovery`,
  },
};

const PRIVATE_PREFIXES = [
  { prefix: '/student', label: 'Student Portal' },
  { prefix: '/mess', label: 'Mess Portal' },
  { prefix: '/admin', label: 'Administration Portal' },
  { prefix: '/notifications', label: 'Notifications' },
];

function upsertMeta(attrName, attrValue, content) {
  let el = document.head.querySelector(`meta[${attrName}="${attrValue}"]`);
  if (!el) {
    el = document.createElement('meta');
    el.setAttribute(attrName, attrValue);
    document.head.appendChild(el);
  }
  el.setAttribute('content', content);
}

function upsertLink(relValue, href) {
  let el = document.head.querySelector(`link[rel="${relValue}"]`);
  if (!el) {
    el = document.createElement('link');
    el.setAttribute('rel', relValue);
    document.head.appendChild(el);
  }
  el.setAttribute('href', href);
}

function resolveRouteMeta(pathname) {
  if (ROUTE_META[pathname]) {
    return ROUTE_META[pathname];
  }

  const privateMatch = PRIVATE_PREFIXES.find((entry) => pathname.startsWith(entry.prefix));
  if (privateMatch) {
    return {
      title: `${privateMatch.label} | Gorebhatta Havyaka Hostel (GBH)`,
      description: `Authenticated ${privateMatch.label.toLowerCase()} for Gorebhatta Havyaka Hostel (GBH).`,
      robots: 'noindex, nofollow',
      canonical: `${SITE_URL}${pathname}`,
    };
  }

  return DEFAULT_META;
}

export default function SeoManager() {
  const { pathname } = useLocation();

  useEffect(() => {
    const meta = resolveRouteMeta(pathname);
    document.title = meta.title;

    upsertMeta('name', 'description', meta.description);
    upsertMeta('name', 'robots', meta.robots);
    upsertLink('canonical', meta.canonical);

    upsertMeta('property', 'og:title', meta.title);
    upsertMeta('property', 'og:description', meta.description);
    upsertMeta('property', 'og:url', meta.canonical);
    upsertMeta('property', 'og:type', 'website');
    upsertMeta('property', 'og:site_name', 'Gorebhatta Havyaka Hostel (GBH)');
    upsertMeta('property', 'og:image', DEFAULT_OG_IMAGE);

    upsertMeta('name', 'twitter:card', 'summary_large_image');
    upsertMeta('name', 'twitter:title', meta.title);
    upsertMeta('name', 'twitter:description', meta.description);
    upsertMeta('name', 'twitter:image', DEFAULT_OG_IMAGE);
  }, [pathname]);

  return null;
}
