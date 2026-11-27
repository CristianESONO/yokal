"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Logo } from "./Logo";
import {
  ADMIN_URL,
  DASHBOARD_URL,
  LOGIN_URL,
  LOGOUT_URL,
  REGISTER_URL,
  SESSION_URL,
} from "../lib/appLinks";

interface SessionState {
  authenticated: boolean;
  name?: string;
  email?: string;
  is_staff?: boolean;
}

const navLinks = [
  { label: "À propos", href: "/a-propos" },
  { label: "Fonctionnalités", href: "/#fonctionnalites" },
  { label: "Comment ça marche", href: "/#etapes" },
  { label: "Tarifs", href: "/#tarifs" },
  { label: "Contact", href: "/contact" },
];

export function SiteHeader() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [session, setSession] = useState<SessionState>({ authenticated: false });

  useEffect(() => {
    let active = true;
    fetch(SESSION_URL, { credentials: "include" })
      .then((res) => (res.ok ? res.json() : { authenticated: false }))
      .then((data: SessionState) => {
        if (active && data && typeof data.authenticated === "boolean") {
          setSession(data);
        }
      })
      .catch(() => {
        // Ignorer en cas d'indisponibilité du backend Django
      });
    return () => {
      active = false;
    };
  }, []);

  const dashboardHref = session.is_staff ? ADMIN_URL : DASHBOARD_URL;

  return (
    <header className="pointer-events-none fixed inset-x-0 top-4 z-50 px-4">
      <nav className="pointer-events-auto mx-auto flex max-w-6xl items-center justify-between gap-3 rounded-full border border-black/5 bg-white/85 py-3 pl-5 pr-3 shadow-lg shadow-black/5 backdrop-blur-md sm:pl-6">
        <Logo className="text-brand-950" />

        {/* Navigation desktop */}
        <div className="hidden items-center gap-7 md:flex">
          {navLinks.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              className="text-sm font-medium text-slate-600 transition-colors hover:text-brand-700"
            >
              {link.label}
            </Link>
          ))}
        </div>

        {/* Actions desktop + bouton mobile */}
        <div className="flex items-center gap-2 sm:gap-3">
          {session.authenticated ? (
            <>
              <a
                href={dashboardHref}
                className="inline-flex max-w-[140px] items-center gap-1.5 truncate rounded-full bg-brand-50 px-3.5 py-2 text-xs font-semibold text-brand-700 transition-colors hover:bg-brand-100 sm:max-w-[200px] sm:text-sm"
                title={session.name || session.email}
              >
                <span className="h-2 w-2 shrink-0 rounded-full bg-emerald-500" />
                <span className="truncate">{session.name || "Mon espace"}</span>
              </a>
              <a
                href={LOGOUT_URL}
                className="hidden items-center rounded-full border border-slate-200 px-4 py-2 text-sm font-medium text-slate-600 transition-colors hover:border-red-200 hover:bg-red-50 hover:text-red-600 sm:inline-flex"
              >
                Déconnexion
              </a>
            </>
          ) : (
            <>
              <a
                href={LOGIN_URL}
                className="inline-flex items-center rounded-full px-3 py-2 text-xs font-semibold text-slate-700 transition-colors hover:text-brand-700 sm:px-3.5 sm:text-sm"
              >
                Connexion
              </a>
              <a
                href={REGISTER_URL}
                className="hidden items-center rounded-full bg-brand-600 px-5 py-2.5 text-sm font-semibold text-white shadow-lg shadow-brand-600/25 transition-transform hover:-translate-y-0.5 sm:inline-flex"
              >
                Commencer
              </a>
            </>
          )}

          {/* Bouton menu mobile */}
          <button
            type="button"
            onClick={() => setMobileMenuOpen((prev) => !prev)}
            aria-label={mobileMenuOpen ? "Fermer le menu" : "Ouvrir le menu"}
            aria-expanded={mobileMenuOpen}
            className="inline-flex h-10 w-10 items-center justify-center rounded-full text-slate-700 transition-colors hover:bg-slate-100 md:hidden"
          >
            {mobileMenuOpen ? (
              <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
              </svg>
            ) : (
              <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M4 6h16M4 12h16M4 18h16" />
              </svg>
            )}
          </button>
        </div>
      </nav>

      {/* Menu déroulant mobile */}
      {mobileMenuOpen && (
        <div className="pointer-events-auto mx-auto mt-2 max-w-6xl rounded-3xl border border-black/5 bg-white/95 p-4 shadow-xl shadow-black/10 backdrop-blur-md md:hidden">
          <div className="flex flex-col gap-1">
            {navLinks.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                onClick={() => setMobileMenuOpen(false)}
                className="rounded-xl px-4 py-2.5 text-sm font-medium text-slate-700 transition-colors hover:bg-slate-50 hover:text-brand-700"
              >
                {link.label}
              </Link>
            ))}
          </div>

          <div className="mt-3 border-t border-slate-100 pt-3">
            {session.authenticated ? (
              <div className="flex flex-col gap-2">
                <a
                  href={dashboardHref}
                  className="flex items-center justify-between rounded-xl bg-brand-50 px-4 py-2.5 text-sm font-semibold text-brand-700"
                >
                  <span className="truncate">{session.name || "Mon espace"}</span>
                  <span className="text-xs font-medium">Tableau de bord →</span>
                </a>
                <a
                  href={LOGOUT_URL}
                  className="flex items-center justify-center rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm font-semibold text-red-600"
                >
                  Déconnexion
                </a>
              </div>
            ) : (
              <div className="flex flex-col gap-2">
                <a
                  href={LOGIN_URL}
                  className="flex items-center justify-center rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700"
                >
                  Connexion
                </a>
                <a
                  href={REGISTER_URL}
                  className="flex items-center justify-center rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white shadow-md shadow-brand-600/20"
                >
                  Commencer
                </a>
              </div>
            )}
          </div>
        </div>
      )}
    </header>
  );
}
