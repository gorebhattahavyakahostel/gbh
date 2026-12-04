import React from 'react';
import { Link } from 'react-router-dom';
import { MapPin, Phone, Calendar, Users, Sparkles, Building2, Sun, Moon } from 'lucide-react';
import { useTheme } from '../../context/ThemeContext';
import Login from './Login';

export default function PublicHome() {
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100 flex flex-col">
      <header className="border-b border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-slate-900/80 backdrop-blur-xs">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-4 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="inline-flex items-center justify-center w-10 h-10 rounded-xl bg-blue-600 text-white font-black text-base shadow-xs shrink-0">
              GBH
            </div>
            <div>
              <p className="text-sm font-bold text-slate-900 dark:text-white leading-tight">
                Gorebhatta Havyaka Hostel
              </p>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Shri Akhila Havyaka Mahasabha
              </p>
            </div>
          </div>

          <button
            onClick={toggleTheme}
            className="p-2.5 rounded-xl bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700 transition-colors"
            title={theme === 'dark' ? 'Switch to Light Theme' : 'Switch to Dark Theme'}
            aria-label="Toggle Theme"
          >
            {theme === 'dark' ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4" />}
          </button>
        </div>
      </header>

      <main className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 py-10 lg:py-14">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-start">
          {/* Institutional Overview */}
          <article className="lg:col-span-7 space-y-8">
            <div className="space-y-4">
              <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-semibold bg-blue-50 dark:bg-blue-950/60 text-blue-700 dark:text-blue-300 border border-blue-200 dark:border-blue-800">
                <Building2 className="w-3.5 h-3.5" aria-hidden="true" />
                Community Student Hostel • Bengaluru
              </span>

              <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-slate-900 dark:text-white">
                Gorebhatta Havyaka Hostel (GBH)
              </h1>

              <p className="text-base sm:text-lg text-slate-600 dark:text-slate-300 leading-relaxed">
                Gorebhatta Havyaka Hostel (short name <strong>GBH</strong>, also known as{' '}
                <strong>Gorebhatt Student Hostel</strong>) is a Havyaka community student hostel associated
                with <strong>Shri Akhila Havyaka Mahasabha</strong>, situated in Havyakanagara,
                Chikkabettahalli, Vidyaranyapura, Bengaluru, Karnataka.
              </p>
            </div>

            {/* Key Facts */}
            <section aria-labelledby="hostel-highlights-heading" className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <h2 id="hostel-highlights-heading" className="sr-only">
                Hostel Highlights
              </h2>
              <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4">
                <div className="flex items-center gap-2 text-blue-600 dark:text-blue-400 text-xs font-semibold uppercase tracking-wider mb-1">
                  <Calendar className="w-4 h-4" aria-hidden="true" />
                  Inaugurated
                </div>
                <p className="text-base font-bold text-slate-900 dark:text-white">1 June 2008</p>
              </div>

              <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4">
                <div className="flex items-center gap-2 text-blue-600 dark:text-blue-400 text-xs font-semibold uppercase tracking-wider mb-1">
                  <Users className="w-4 h-4" aria-hidden="true" />
                  Capacity
                </div>
                <p className="text-base font-bold text-slate-900 dark:text-white">Approx. 80 Students</p>
              </div>

              <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4">
                <div className="flex items-center gap-2 text-blue-600 dark:text-blue-400 text-xs font-semibold uppercase tracking-wider mb-1">
                  <Sparkles className="w-4 h-4" aria-hidden="true" />
                  Motto &amp; Program
                </div>
                <p className="text-base font-bold text-slate-900 dark:text-white">Disha</p>
              </div>
            </section>

            {/* About & Community Life */}
            <section
              aria-labelledby="about-hostel-heading"
              className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-6 space-y-3"
            >
              <h2 id="about-hostel-heading" className="text-lg font-bold text-slate-900 dark:text-white">
                About &amp; Cultural Activities
              </h2>
              <p className="text-sm text-slate-600 dark:text-slate-300 leading-relaxed">
                Established to support student accommodation in northern Bengaluru near Chikkabettahalli and
                Vidyaranyapura, Gorebhatta Havyaka Hostel brings residents together for cultural and educational
                programs guided by the motto <strong>Disha</strong>, alongside traditional celebrations including{' '}
                <strong>Sharada Puja</strong> during Navratri.
              </p>
            </section>

            {/* Location & Contact */}
            <section
              aria-labelledby="location-contact-heading"
              className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-6 space-y-4"
            >
              <h2 id="location-contact-heading" className="text-lg font-bold text-slate-900 dark:text-white">
                Location &amp; Contact Information
              </h2>
              <div className="space-y-3 text-sm text-slate-600 dark:text-slate-300">
                <div className="flex items-start gap-3">
                  <MapPin className="w-4 h-4 text-blue-600 dark:text-blue-400 mt-1 shrink-0" aria-hidden="true" />
                  <address className="not-italic leading-relaxed">
                    2nd Main, 1st Cross, Havyakanagara, Chikkabettahalli, Vidyaranyapura,
                    <br />
                    Bengaluru, Karnataka – 560097, India
                  </address>
                </div>
                <div className="flex items-center gap-3">
                  <Phone className="w-4 h-4 text-blue-600 dark:text-blue-400 shrink-0" aria-hidden="true" />
                  <a
                    href="tel:+919481679451"
                    className="font-semibold text-blue-600 dark:text-blue-400 hover:underline"
                  >
                    +91 94816 79451
                  </a>
                </div>
              </div>
            </section>
          </article>

          {/* Existing Portal Sign-In Card */}
          <aside className="lg:col-span-5 flex justify-center lg:justify-end" aria-label="Hostel Mess Portal Login">
            <Login embedded />
          </aside>
        </div>
      </main>

      <footer className="border-t border-slate-200 dark:border-slate-800 bg-white/60 dark:bg-slate-900/60">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-5 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 text-xs text-slate-500 dark:text-slate-400">
          <p>
            Gorebhatta Havyaka Hostel (GBH) • Associated with Shri Akhila Havyaka Mahasabha
          </p>
          <nav aria-label="Portal utility links" className="flex flex-wrap items-center gap-4">
            <Link to="/login" className="hover:text-blue-600 dark:hover:text-blue-400">
              Member Login
            </Link>
            <Link to="/forgot-password" className="hover:text-blue-600 dark:hover:text-blue-400">
              Student Password Reset
            </Link>
            <Link to="/mess-recovery" className="hover:text-blue-600 dark:hover:text-blue-400">
              Mess Recovery
            </Link>
          </nav>
        </div>
      </footer>
    </div>
  );
}
