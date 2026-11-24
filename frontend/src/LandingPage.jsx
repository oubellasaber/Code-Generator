import React from "react";
import { Code2, ArrowRight, Sun, Moon } from "lucide-react";
import "./LandingPage.css";

export default function LandingPage({ onOpenLogin, onOpenRegister, theme, onToggleTheme }) {
  return (
    <div className="landing-screen">
      {/* ── TOP NAVBAR ── */}
      <header className="landing-navbar">
        <div className="landing-brand">
          <div className="landing-brand-icon">
            <Code2 size={22} />
          </div>
          <span className="landing-brand-name">Code Generator</span>
        </div>

        <div className="landing-nav-actions">
          <button
            type="button"
            onClick={onToggleTheme}
            className="btn-theme-toggle"
            aria-label="Basculer le thème"
            title={theme === "dark" ? "Passer en mode clair" : "Passer en mode sombre"}
          >
            {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
          </button>
          <button
            type="button"
            onClick={onOpenLogin}
            className="btn-nav-connexion"
          >
            Connexion
          </button>
          <button
            type="button"
            onClick={onOpenRegister}
            className="btn-nav-inscription"
          >
            S'inscrire
          </button>
        </div>
      </header>

      {/* ── MAIN HERO (UNE SEULE PAGE, PAS DE SCROLL) ── */}
      <main className="landing-main">
        {/* Colonne gauche : Description & CTA */}
        <div className="landing-left">
          <div className="landing-tag">
            <div className="landing-tag-icon">
              <Code2 size={16} />
            </div>
            <span className="landing-tag-text">Code Generator</span>
          </div>

          <h1 className="landing-title">
            Votre Assistant IA en <br />
            <span className="title-highlight">Génération de Code</span>
          </h1>

          <p className="landing-description">
            Analysez, concevez et comprenez mieux vos programmes en{" "}
            <strong>Python</strong> et <strong>Java</strong> grâce à l'intelligence artificielle.
            Bénéficiez d'un smart caching instantané, d'explications algorithmiques
            multi-niveaux et d'une validation AST déterministe.
          </p>

          <div className="landing-cta-wrapper">
            <button
              type="button"
              onClick={onOpenRegister}
              className="btn-cta-commencez"
            >
              <span>Commencez</span>
              <ArrowRight size={18} />
            </button>
          </div>
        </div>

        {/* Colonne droite : Le Logo (Agrandit, sans effet de survol) */}
        <div className="landing-right">
          <div className="landing-logo-container">
            <img
              src={`${process.env.PUBLIC_URL || ""}/logo-codegen.png`}
              alt="Code Generator - AI Code Assistant"
              className="landing-illustration-logo"
            />
          </div>
        </div>
      </main>
    </div>
  );
}
