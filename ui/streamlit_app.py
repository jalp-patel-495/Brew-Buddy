"""Streamlit web interface for Brew Buddy — Premium Coffee AI Assistant."""

from __future__ import annotations

import html
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import optimized
from app.config import (
    _PLACEHOLDER_KEYS,
    DEFAULT_MODELS,
    PROJECT_ROOT as CONFIG_ROOT,
    ConfigurationError,
    MissingAPIKeyError,
    Settings,
    load_settings,
)
from app.history import ChatHistoryStore, DEFAULT_DB_PATH
from app.kb_loader import KnowledgeBaseError, get_kb_entries
from app.llm import LLMAPIError

WELCOME_SUGGESTIONS: tuple[tuple[str, str, str], ...] = (
    ("☕", "How do I make cold brew at home?", "Step-by-step recipe & ratio"),
    ("🫘", "How should I store coffee beans?", "Freshness, containers & shelf life"),
    ("⚡", "How much caffeine is in cold brew?", "Compare cold brew vs. instant"),
    ("📦", "Help me with my coffee order.", "Shipping times & order support"),
)

_DAILY_BREW_LOGO_SVG = (
    '<svg width="36" height="36" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
    '<rect x="4" y="4" width="56" height="56" rx="16" fill="#492719" stroke="#C78B4A" stroke-width="2"/>'
    '<path d="M25 20C25 16 29 14 29 10" stroke="#C78B4A" stroke-width="2.6" stroke-linecap="round"/>'
    '<path d="M32 19C32 15 36 13 36 9" stroke="#C78B4A" stroke-width="2.6" stroke-linecap="round"/>'
    '<path d="M39 20C39 16 42 14 42 11" stroke="#C78B4A" stroke-width="2.6" stroke-linecap="round"/>'
    '<path d="M18 27H44V36C44 43.18 38.18 49 31 49C23.82 49 18 43.18 18 36V27Z" fill="#FFF7ED"/>'
    '<ellipse cx="31" cy="27" rx="13" ry="3.8" fill="#FFFFFF"/>'
    '<ellipse cx="31" cy="27.2" rx="10" ry="2.4" fill="#492719"/>'
    '<path d="M44 30H47C49.76 30 52 32.24 52 35C52 37.76 49.76 40 47 40H43.5" stroke="#FFF7ED" stroke-width="3.2" stroke-linecap="round"/>'
    "</svg>"
)

_BREW_BUDDY_AVATAR_SVG = (
    '<svg width="42" height="42" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
    '<circle cx="24" cy="24" r="21.5" fill="#32190F" stroke="#C78B4A" stroke-width="2.2"/>'
    '<circle cx="24" cy="24" r="14" fill="#FFF7ED"/>'
    '<path d="M24 31.2C24 31.2 17.4 26.6 17.4 21.8C17.4 19.7 19.1 18.2 21 18.2C22.3 18.2 23.4 18.9 24 19.9C24.6 18.9 25.7 18.2 27 18.2C28.9 18.2 30.6 19.7 30.6 21.8C30.6 26.6 24 31.2 24 31.2Z" fill="#C78B4A"/>'
    '<circle cx="38" cy="38" r="5.2" fill="#22C55E" stroke="#FFF7ED" stroke-width="2"/>'
    "</svg>"
)

_WELCOME_CUP_SVG = (
    '<svg width="74" height="74" viewBox="0 0 72 72" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
    '<circle cx="36" cy="36" r="33" fill="#32190F" stroke="#C78B4A" stroke-width="2.5"/>'
    '<circle cx="36" cy="36" r="27" fill="#492719" opacity="0.65"/>'
    '<path d="M27 23C27 19.5 30.5 17.5 30.5 14" stroke="#C78B4A" stroke-width="2.6" stroke-linecap="round"/>'
    '<path d="M36 22C36 18.5 39.5 16.5 39.5 12.5" stroke="#C78B4A" stroke-width="2.6" stroke-linecap="round"/>'
    '<path d="M45 23C45 19.5 47.5 17.5 47.5 14.5" stroke="#C78B4A" stroke-width="2.6" stroke-linecap="round"/>'
    '<path d="M21 30H49V39C49 46.18 43.18 52 36 52H34C26.82 52 21 46.18 21 39V30Z" fill="#FFF7ED"/>'
    '<ellipse cx="35" cy="30.2" rx="10.5" ry="2.4" fill="#C78B4A"/>'
    '<path d="M49 33H52.5C54.99 33 57 35.01 57 37.5C57 39.99 54.99 42 52.5 42H49" stroke="#FFF7ED" stroke-width="3.2" stroke-linecap="round"/>'
    "</svg>"
)

CUSTOM_CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');
:root {
--dark-coffee: #32190F;
--espresso: #492719;
--caramel: #C78B4A;
--cream: #FFF7ED;
--soft-white: #FFFFFF;
--text-primary: #29211D;
--text-muted: #8B796B;
--success: #22C55E;
--border-warm: #E8D8C5;
--shadow-soft: 0 6px 22px rgba(50, 25, 15, 0.06);
--shadow-card: 0 10px 28px rgba(50, 25, 15, 0.08);
}
html, body, .stApp {
background-color: var(--cream);
background-image: radial-gradient(circle at 85% 8%, rgba(199, 139, 74, 0.11) 0%, transparent 42%), radial-gradient(circle at 12% 92%, rgba(73, 39, 25, 0.05) 0%, transparent 38%);
color: var(--text-primary);
font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
overflow-x: hidden;
scroll-behavior: smooth;
}
header[data-testid="stHeader"],
div[data-testid="stToolbar"] {
background-color: transparent !important;
border: none !important;
box-shadow: none !important;
}
div[data-testid="stToolbarActions"],
div[data-testid="stAppDeployButton"],
div[data-testid="stMainMenu"],
#MainMenu {
display: none !important;
}
button[data-testid="stExpandSidebarButton"] {
display: inline-flex !important;
visibility: visible !important;
opacity: 1 !important;
color: var(--espresso) !important;
background-color: var(--soft-white) !important;
border: 1px solid var(--caramel) !important;
border-radius: 10px !important;
padding: 0.25rem 0.45rem !important;
box-shadow: 0 2px 10px rgba(50, 25, 15, 0.12) !important;
transition: all 0.2s ease !important;
}
button[data-testid="stExpandSidebarButton"] span,
button[data-testid="stExpandSidebarButton"] svg {
color: var(--espresso) !important;
fill: var(--espresso) !important;
}
button[data-testid="stExpandSidebarButton"]:hover {
background-color: var(--espresso) !important;
color: var(--cream) !important;
transform: translateY(-1px);
}
button[data-testid="stExpandSidebarButton"]:hover span,
button[data-testid="stExpandSidebarButton"]:hover svg {
color: var(--cream) !important;
fill: var(--cream) !important;
}
.block-container {
padding-top: 0.75rem;
padding-bottom: 6rem;
max-width: 900px;
}
section[data-testid="stSidebar"] {
background: #32190F;
color: #FFF7ED;
border-right: 1px solid rgba(255, 247, 237, 0.14);
transition: width 0.25s cubic-bezier(0.22, 1, 0.36, 1), transform 0.25s ease;
}
section[data-testid="stSidebar"] > div:first-child {
padding: 0.85rem 0.75rem 0.75rem 0.75rem;
display: flex;
flex-direction: column;
}
section[data-testid="stSidebar"] div[data-testid="stVerticalBlock"] {
gap: 0.5rem !important;
}
section[data-testid="stSidebar"] h1,
section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] h3,
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] li,
section[data-testid="stSidebar"] span,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] summary {
color: #FFF7ED !important;
}
section[data-testid="stSidebar"] div[data-testid="stCaptionContainer"] p {
color: #D6BBA7 !important;
font-size: 0.82rem !important;
}
.sidebar-top-brand {
display: flex;
align-items: center;
gap: 0.65rem;
padding: 0.1rem 0.15rem 0.7rem 0.15rem;
border-bottom: 1px solid rgba(255, 247, 237, 0.14);
margin-bottom: 0.25rem;
}
.sidebar-brand-name {
font-family: 'Playfair Display', Georgia, serif;
font-size: 1.22rem;
font-weight: 700;
color: #FFF7ED;
line-height: 1.1;
}
.sidebar-brand-sub {
font-size: 0.73rem;
color: #C78B4A;
font-weight: 600;
letter-spacing: 0.02em;
}
.history-group-label {
font-size: 0.7rem;
font-weight: 700;
text-transform: uppercase;
letter-spacing: 0.06em;
color: #D6BBA7 !important;
margin: 0.35rem 0 0.1rem 0.25rem;
}
.st-key-sidebar_history_scroll {
max-height: calc(100vh - 340px);
overflow-y: auto !important;
overflow-x: hidden !important;
padding: 2px 3px 2px 0;
margin: 0;
}
.st-key-sidebar_history_scroll::-webkit-scrollbar {
width: 5px;
}
.st-key-sidebar_history_scroll::-webkit-scrollbar-track {
background: rgba(255, 247, 237, 0.05);
border-radius: 999px;
}
.st-key-sidebar_history_scroll::-webkit-scrollbar-thumb {
background: rgba(199, 139, 74, 0.5);
border-radius: 999px;
}
.st-key-sidebar_history_scroll [data-testid="stVerticalBlock"] {
gap: 8px !important;
}
.st-key-sidebar_history_scroll div[data-testid="stHorizontalBlock"] {
flex-wrap: nowrap !important;
align-items: center !important;
gap: 4px !important;
margin: 0 !important;
padding: 0 !important;
min-height: 46px !important;
}
.sidebar-profile-card {
display: flex;
align-items: center;
gap: 0.65rem;
padding: 0.55rem 0.65rem;
margin-top: 0.35rem;
margin-bottom: 0.15rem;
border-radius: 12px;
background-color: #492719;
border: 1px solid rgba(255, 247, 237, 0.14);
}
.sidebar-profile-avatar {
width: 32px;
height: 32px;
border-radius: 50%;
background: linear-gradient(135deg, #C78B4A 0%, #A96E32 100%);
color: #32190F;
font-weight: 700;
font-size: 0.8rem;
display: flex;
align-items: center;
justify-content: center;
flex-shrink: 0;
}
.sidebar-profile-name {
font-size: 0.82rem;
font-weight: 600;
color: #FFF7ED !important;
line-height: 1.15;
}
.sidebar-profile-role {
font-size: 0.72rem;
color: #D6BBA7 !important;
}
section[data-testid="stSidebar"] div[data-testid="stTextInput"] input {
background-color: #492719 !important;
color: #FFF7ED !important;
border: 1px solid rgba(255, 247, 237, 0.16) !important;
border-radius: 10px !important;
font-size: 0.85rem !important;
min-height: 38px !important;
transition: border-color 0.18s ease, box-shadow 0.18s ease;
}
section[data-testid="stSidebar"] div[data-testid="stTextInput"] input:focus {
border-color: #C78B4A !important;
box-shadow: 0 0 0 2px rgba(199, 139, 74, 0.28) !important;
}
section[data-testid="stSidebar"] div[data-testid="stTextInput"] input::placeholder {
color: #D6BBA7 !important;
opacity: 0.85 !important;
}
.st-key-new_chat_btn button,
.st-key-new_chat_btn button[data-testid="stBaseButton-primary"],
.st-key-new_chat_btn button[kind="primary"] {
background: linear-gradient(135deg, #C78B4A 0%, #B87B3B 100%) !important;
color: #32190F !important;
border: none !important;
border-radius: 11px !important;
font-weight: 700 !important;
font-size: 14px !important;
min-height: 44px !important;
height: 44px !important;
padding: 0 0.85rem !important;
display: flex !important;
align-items: center !important;
justify-content: flex-start !important;
box-shadow: 0 4px 12px rgba(0, 0, 0, 0.22) !important;
transition: transform 0.16s ease, filter 0.16s ease !important;
}
.st-key-new_chat_btn button:hover {
transform: translateY(-1px);
filter: brightness(1.06);
}
.st-key-new_chat_btn button p,
.st-key-new_chat_btn button span,
.st-key-new_chat_btn button div[data-testid="stMarkdownContainer"] {
color: #32190F !important;
font-size: 14px !important;
font-weight: 700 !important;
opacity: 1 !important;
margin: 0 !important;
}
.st-key-sidebar_history_scroll button[data-testid="stBaseButton-secondary"],
.st-key-sidebar_history_scroll button[kind="secondary"] {
background-color: transparent !important;
background-image: none !important;
color: #FFF7ED !important;
border: 1px solid rgba(255, 247, 237, 0.08) !important;
border-radius: 10px !important;
min-height: 46px !important;
height: 46px !important;
padding: 0 0.7rem !important;
display: flex !important;
align-items: center !important;
justify-content: flex-start !important;
text-align: left !important;
opacity: 1 !important;
transition: background-color 0.16s ease, border-color 0.16s ease !important;
}
.st-key-sidebar_history_scroll button[data-testid="stBaseButton-secondary"]:hover,
.st-key-sidebar_history_scroll button[kind="secondary"]:hover {
background-color: #492719 !important;
border-color: rgba(255, 247, 237, 0.16) !important;
color: #FFF7ED !important;
}
.st-key-sidebar_history_scroll button[data-testid="stBaseButton-primary"],
.st-key-sidebar_history_scroll button[kind="primary"] {
background-color: #492719 !important;
background-image: none !important;
color: #FFF7ED !important;
border: 1px solid rgba(199, 139, 74, 0.45) !important;
border-left: 3.5px solid #C78B4A !important;
border-radius: 10px !important;
min-height: 46px !important;
height: 46px !important;
padding: 0 0.7rem !important;
display: flex !important;
align-items: center !important;
justify-content: flex-start !important;
text-align: left !important;
opacity: 1 !important;
}
.st-key-sidebar_history_scroll button p,
.st-key-sidebar_history_scroll button span,
.st-key-sidebar_history_scroll button div[data-testid="stMarkdownContainer"] {
color: #FFF7ED !important;
opacity: 1 !important;
font-size: 14px !important;
font-weight: 500 !important;
line-height: 1.35 !important;
margin: 0 !important;
width: 100% !important;
text-align: left !important;
overflow: hidden !important;
text-overflow: ellipsis !important;
white-space: nowrap !important;
display: block !important;
}
.st-key-sidebar_history_scroll button[kind="primary"] p,
.st-key-sidebar_history_scroll button[data-testid="stBaseButton-primary"] p {
font-weight: 600 !important;
color: #FFF7ED !important;
}
.st-key-clear_all_ask_btn button,
.st-key-sidebar_settings_btn button,
.st-key-confirm_clear_all_btn button,
.st-key-cancel_clear_all_btn button {
background-color: #492719 !important;
background-image: none !important;
color: #FFF7ED !important;
border: 1px solid rgba(255, 247, 237, 0.14) !important;
border-radius: 10px !important;
min-height: 40px !important;
padding: 0.38rem 0.7rem !important;
font-size: 13.5px !important;
display: flex !important;
align-items: center !important;
justify-content: center !important;
opacity: 1 !important;
transition: background-color 0.16s ease, border-color 0.16s ease !important;
}
.st-key-clear_all_ask_btn button p,
.st-key-sidebar_settings_btn button p,
.st-key-confirm_clear_all_btn button p,
.st-key-cancel_clear_all_btn button p,
.st-key-clear_all_ask_btn button span,
.st-key-sidebar_settings_btn button span,
.st-key-confirm_clear_all_btn button span,
.st-key-cancel_clear_all_btn button span {
color: #FFF7ED !important;
opacity: 1 !important;
font-size: 13.5px !important;
font-weight: 600 !important;
margin: 0 !important;
}
.st-key-clear_all_ask_btn button:hover,
.st-key-sidebar_settings_btn button:hover,
.st-key-confirm_clear_all_btn button:hover,
.st-key-cancel_clear_all_btn button:hover {
background-color: #5C3220 !important;
border-color: #C78B4A !important;
}
.st-key-sidebar_history_scroll div[data-testid="stPopover"] {
opacity: 0;
transition: opacity 0.16s ease;
}
.st-key-sidebar_history_scroll div[data-testid="stHorizontalBlock"]:hover div[data-testid="stPopover"],
.st-key-sidebar_history_scroll div[data-testid="stHorizontalBlock"]:focus-within div[data-testid="stPopover"],
.st-key-sidebar_history_scroll div[data-testid="stHorizontalBlock"]:has(button[kind="primary"]) div[data-testid="stPopover"],
.st-key-sidebar_history_scroll div[data-testid="stHorizontalBlock"]:has(button[data-testid="stBaseButton-primary"]) div[data-testid="stPopover"] {
opacity: 1 !important;
}
@media (hover: none) {
.st-key-sidebar_history_scroll div[data-testid="stPopover"] {
opacity: 0.9 !important;
}
}
section[data-testid="stSidebar"] div[data-testid="stPopover"] > button {
background-color: transparent !important;
color: #D6BBA7 !important;
border: 1px solid transparent !important;
border-radius: 8px !important;
padding: 0 !important;
min-height: 36px !important;
height: 36px !important;
width: 100% !important;
display: flex !important;
align-items: center !important;
justify-content: center !important;
}
section[data-testid="stSidebar"] div[data-testid="stPopover"] > button p,
section[data-testid="stSidebar"] div[data-testid="stPopover"] > button span,
section[data-testid="stSidebar"] div[data-testid="stPopover"] > button svg {
color: #D6BBA7 !important;
fill: #D6BBA7 !important;
opacity: 1 !important;
}
section[data-testid="stSidebar"] div[data-testid="stPopover"] > button:hover {
background-color: #492719 !important;
border-color: rgba(199, 139, 74, 0.45) !important;
color: #FFF7ED !important;
}
section[data-testid="stSidebar"] div[data-testid="stPopover"] > button:hover p,
section[data-testid="stSidebar"] div[data-testid="stPopover"] > button:hover svg {
color: #FFF7ED !important;
fill: #FFF7ED !important;
}
div[data-testid="stPopoverBody"] {
background-color: #FFFFFF !important;
color: #32190F !important;
border: 1.5px solid #D8B98C !important;
border-radius: 12px !important;
box-shadow: 0 12px 28px rgba(50, 25, 15, 0.22) !important;
}
div[data-testid="stPopoverBody"] label,
div[data-testid="stPopoverBody"] p,
div[data-testid="stPopoverBody"] span {
color: #32190F !important;
}
div[data-testid="stPopoverBody"] input {
background-color: #FFF7ED !important;
color: #32190F !important;
border: 1px solid #D8B98C !important;
}
div[data-testid="stPopoverBody"] button {
background-color: #FFFFFF !important;
color: #32190F !important;
border: 1.5px solid #D8B98C !important;
border-radius: 10px !important;
}
div[data-testid="stPopoverBody"] button:hover {
background-color: #FFF0DC !important;
border-color: #C78B4A !important;
}
.saas-header-bar {
display: flex;
align-items: center;
justify-content: space-between;
gap: 0.75rem;
padding: 0.45rem 0.2rem 0.75rem 0.2rem;
border-bottom: 1px solid var(--border-warm);
margin-bottom: 0.5rem;
}
.saas-header-left {
display: flex;
align-items: center;
gap: 0.75rem;
min-width: 0;
}
.saas-header-title {
font-family: 'Playfair Display', Georgia, serif;
font-size: 1.24rem;
font-weight: 700;
color: var(--dark-coffee);
margin: 0;
line-height: 1.1;
}
.saas-header-sub {
font-size: 0.79rem;
color: var(--text-muted);
white-space: nowrap;
overflow: hidden;
text-overflow: ellipsis;
}
.status-pill {
display: inline-flex;
align-items: center;
gap: 0.38rem;
background-color: #ECFDF3;
color: #15803D;
border: 1px solid rgba(34, 197, 94, 0.38);
border-radius: 999px;
padding: 0.22rem 0.68rem;
font-size: 0.74rem;
font-weight: 600;
white-space: nowrap;
}
.status-dot {
width: 8px;
height: 8px;
border-radius: 50%;
background-color: var(--success);
box-shadow: 0 0 0 3px rgba(34, 197, 94, 0.2);
display: inline-block;
animation: pulseDot 2.2s infinite ease-in-out;
}
@keyframes pulseDot {
0%, 100% { box-shadow: 0 0 0 2px rgba(34, 197, 94, 0.25); }
50% { box-shadow: 0 0 0 5px rgba(34, 197, 94, 0.08); }
}
.welcome-hero {
display: flex;
flex-direction: column;
align-items: center;
text-align: center;
padding: 1.85rem 1.4rem 1.35rem 1.4rem;
margin: 0.35rem auto 1rem auto;
border-radius: 24px;
background: linear-gradient(180deg, rgba(255, 255, 255, 0.88) 0%, rgba(255, 247, 237, 0.7) 100%);
border: 1px solid var(--border-warm);
box-shadow: var(--shadow-soft);
animation: brewFadeIn 0.32s ease-out;
}
.welcome-badge {
display: inline-flex;
align-items: center;
gap: 0.35rem;
margin-top: 0.7rem;
padding: 0.2rem 0.72rem;
border-radius: 999px;
background-color: rgba(199, 139, 74, 0.14);
color: var(--espresso);
border: 1px solid rgba(199, 139, 74, 0.35);
font-size: 0.74rem;
font-weight: 600;
}
.welcome-title {
font-family: 'Playfair Display', Georgia, serif;
font-size: 2.05rem;
font-weight: 700;
color: var(--dark-coffee);
margin: 0.55rem 0 0.15rem 0;
}
.welcome-sub {
font-size: 0.94rem;
color: var(--text-muted);
font-weight: 600;
margin: 0;
}
.welcome-prompt {
font-size: 1.08rem;
color: var(--text-primary);
margin-top: 0.65rem;
margin-bottom: 0;
font-weight: 500;
}
@keyframes brewFadeIn {
from { opacity: 0; transform: translateY(7px); }
to { opacity: 1; transform: translateY(0); }
}
.role-flag-user,
.role-flag-ai {
display: none;
}
div[data-testid="stChatMessage"] {
animation: brewFadeIn 0.24s ease-out;
border-radius: 18px;
padding: 0.9rem 1.1rem;
margin-bottom: 0.55rem;
overflow: visible !important;
height: auto !important;
}
div[data-testid="stChatMessage"]:has(.role-flag-user) {
margin-left: auto !important;
margin-right: 0 !important;
width: fit-content !important;
min-width: 130px;
max-width: 72% !important;
flex-direction: row-reverse !important;
align-items: flex-end !important;
gap: 0.65rem !important;
background: #32190F !important;
color: #FFF7ED !important;
border: 1px solid #492719 !important;
border-radius: 18px 18px 4px 18px !important;
box-shadow: 0 4px 14px rgba(50, 25, 15, 0.14) !important;
}
div[data-testid="stChatMessage"]:has(.role-flag-user) div[data-testid="stMarkdownContainer"],
div[data-testid="stChatMessage"]:has(.role-flag-user) p,
div[data-testid="stChatMessage"]:has(.role-flag-user) li,
div[data-testid="stChatMessage"]:has(.role-flag-user) strong,
div[data-testid="stChatMessage"]:has(.role-flag-user) span {
color: #FFF7ED !important;
line-height: 1.55 !important;
font-size: 0.94rem !important;
margin-bottom: 0.25rem !important;
}
div[data-testid="stChatMessage"]:has(.role-flag-user) .msg-time {
color: rgba(255, 247, 237, 0.78) !important;
text-align: right;
margin-top: 0.2rem;
}
div[data-testid="stChatMessage"]:has(.role-flag-ai) {
margin-right: auto !important;
margin-left: 0 !important;
max-width: 88% !important;
align-items: flex-start !important;
gap: 0.7rem !important;
background-color: #FFFFFF !important;
color: #29211D !important;
border: 1px solid #E8D8C5 !important;
border-radius: 18px 18px 18px 4px !important;
box-shadow: 0 4px 16px rgba(50, 25, 15, 0.05) !important;
}
div[data-testid="stChatMessage"]:has(.role-flag-ai) div[data-testid="stMarkdownContainer"] {
color: #29211D;
line-height: 1.68;
font-size: 0.95rem;
}
div[data-testid="stChatMessage"]:has(.role-flag-ai) h1,
div[data-testid="stChatMessage"]:has(.role-flag-ai) h2,
div[data-testid="stChatMessage"]:has(.role-flag-ai) h3,
div[data-testid="stChatMessage"]:has(.role-flag-ai) h4 {
color: #32190F !important;
font-weight: 700 !important;
line-height: 1.3 !important;
margin: 0.85rem 0 0.4rem 0 !important;
}
div[data-testid="stChatMessage"]:has(.role-flag-ai) p {
margin-bottom: 0.62rem !important;
line-height: 1.68 !important;
}
div[data-testid="stChatMessage"]:has(.role-flag-ai) ul,
div[data-testid="stChatMessage"]:has(.role-flag-ai) ol {
margin: 0.35rem 0 0.65rem 0 !important;
padding-left: 1.35rem !important;
}
div[data-testid="stChatMessage"]:has(.role-flag-ai) li {
margin-bottom: 0.3rem !important;
line-height: 1.6 !important;
}
div[data-testid="stChatMessage"]:has(.role-flag-ai) strong {
color: #32190F;
font-weight: 700;
}
div[data-testid="stChatMessage"]:has(.role-flag-ai) blockquote {
border-left: 3.5px solid #C78B4A !important;
background-color: #FFF7ED !important;
color: #492719 !important;
padding: 0.5rem 0.9rem !important;
margin: 0.6rem 0 !important;
border-radius: 0 10px 10px 0 !important;
}
div[data-testid="stChatMessage"]:has(.role-flag-ai) code {
background-color: #FFF0DC;
color: #32190F;
border: 1px solid #E8D8C5;
padding: 0.1rem 0.36rem;
border-radius: 6px;
font-size: 0.86em;
}
div[data-testid="stChatMessage"]:has(.role-flag-ai) pre,
div[data-testid="stChatMessage"]:has(.role-flag-ai) div[data-testid="stCode"] pre {
background-color: #32190F !important;
color: #FFF7ED !important;
border-radius: 12px !important;
border: 1px solid #492719 !important;
padding: 0.85rem 1rem !important;
overflow-x: auto !important;
}
div[data-testid="stChatMessage"]:has(.role-flag-ai) pre code {
background-color: transparent !important;
color: #FFF7ED !important;
border: none !important;
padding: 0 !important;
font-size: 0.86rem !important;
}
div[data-testid="stChatMessage"]:has(.role-flag-ai) pre button,
div[data-testid="stChatMessage"]:has(.role-flag-ai) button[data-testid="stCodeCopyButton"] {
color: #FFF7ED !important;
background-color: rgba(73, 39, 25, 0.85) !important;
border: 1px solid rgba(199, 139, 74, 0.4) !important;
border-radius: 8px !important;
opacity: 0.92 !important;
}
div[data-testid="stChatMessage"]:has(.role-flag-ai) pre button:hover,
div[data-testid="stChatMessage"]:has(.role-flag-ai) button[data-testid="stCodeCopyButton"]:hover {
background-color: #C78B4A !important;
color: #32190F !important;
}
div[data-testid="stChatMessage"]:has(.role-flag-ai) table {
width: 100%;
border-collapse: collapse;
margin: 0.55rem 0;
background-color: #FFF7ED;
border-radius: 10px;
overflow: hidden;
}
div[data-testid="stChatMessage"]:has(.role-flag-ai) th,
div[data-testid="stChatMessage"]:has(.role-flag-ai) td {
border: 1px solid #E8D8C5;
padding: 0.45rem 0.65rem;
text-align: left;
font-size: 0.88rem;
}
div[data-testid="stChatMessage"]:has(.role-flag-ai) th {
background-color: #F4E3CE;
color: #32190F;
font-weight: 700;
}
.msg-time {
font-size: 0.72rem;
color: #8B796B;
margin-top: 0.35rem;
}
[class*="st-key-ai_toolbar_"] {
margin-top: 0.2rem !important;
}
[class*="st-key-ai_toolbar_"] button,
[class*="st-key-ai_toolbar_"] button[data-testid="stBaseButton-secondary"],
[class*="st-key-ai_toolbar_"] button[kind="secondary"],
[class*="st-key-user_edit_bar_"] button {
background-color: transparent !important;
background-image: none !important;
color: #8B796B !important;
border: 1px solid transparent !important;
border-radius: 9px !important;
min-height: 32px !important;
height: 32px !important;
padding: 0.15rem 0.52rem !important;
font-size: 0.8rem !important;
font-weight: 600 !important;
box-shadow: none !important;
transform: none !important;
transition: background-color 0.15s ease, color 0.15s ease, border-color 0.15s ease !important;
}
[class*="st-key-ai_toolbar_"] button p,
[class*="st-key-ai_toolbar_"] button span,
[class*="st-key-user_edit_bar_"] button p,
[class*="st-key-user_edit_bar_"] button span {
color: #8B796B !important;
font-size: 0.8rem !important;
margin: 0 !important;
}
[class*="st-key-ai_toolbar_"] button:hover,
[class*="st-key-user_edit_bar_"] button:hover {
background-color: #FFF0DC !important;
border-color: #E8D8C5 !important;
color: #32190F !important;
transform: translateY(-1px) !important;
box-shadow: none !important;
}
[class*="st-key-ai_toolbar_"] button:hover p,
[class*="st-key-ai_toolbar_"] button:hover span,
[class*="st-key-user_edit_bar_"] button:hover p,
[class*="st-key-user_edit_bar_"] button:hover span {
color: #32190F !important;
}
[class*="st-key-ai_toolbar_"] button[kind="primary"],
[class*="st-key-ai_toolbar_"] button[data-testid="stBaseButton-primary"] {
background-color: #FFF0DC !important;
border-color: #C78B4A !important;
color: #32190F !important;
}
[class*="st-key-ai_toolbar_"] button[kind="primary"] p,
[class*="st-key-ai_toolbar_"] button[data-testid="stBaseButton-primary"] p {
color: #32190F !important;
font-weight: 700 !important;
}
[class*="st-key-user_edit_bar_"] {
display: flex !important;
justify-content: flex-end !important;
margin-top: -0.25rem !important;
margin-bottom: 0.45rem !important;
}
.typing-card {
background-color: var(--soft-white);
border: 1px solid var(--border-warm);
border-radius: 20px 20px 20px 4px;
padding: 0.95rem 1.15rem;
max-width: 82%;
box-shadow: var(--shadow-soft);
margin-bottom: 0.75rem;
animation: brewFadeIn 0.2s ease-out;
}
.typing-header {
display: flex;
align-items: center;
gap: 0.5rem;
font-size: 0.84rem;
font-weight: 600;
color: var(--espresso);
margin-bottom: 0.55rem;
}
.typing-dots {
display: inline-flex;
gap: 4px;
align-items: center;
}
.typing-dots span {
width: 6px;
height: 6px;
border-radius: 50%;
background-color: var(--caramel);
display: inline-block;
animation: typingBounce 1.2s infinite ease-in-out;
}
.typing-dots span:nth-child(2) { animation-delay: 0.18s; }
.typing-dots span:nth-child(3) { animation-delay: 0.36s; }
@keyframes typingBounce {
0%, 80%, 100% { transform: translateY(0); opacity: 0.45; }
40% { transform: translateY(-4px); opacity: 1; }
}
.skeleton-line {
height: 10px;
border-radius: 999px;
margin-top: 0.4rem;
background: linear-gradient(90deg, #F3E5D5 25%, #FFF7ED 50%, #F3E5D5 75%);
background-size: 200% 100%;
animation: brewShimmer 1.4s infinite linear;
}
@keyframes brewShimmer {
from { background-position: 200% 0; }
to { background-position: -200% 0; }
}
section[data-testid="stMain"] div[data-testid="stButton"] > button,
section[data-testid="stMain"] button[data-testid="stBaseButton-secondary"],
section[data-testid="stMain"] button[kind="secondary"],
div[data-testid="stDialog"] div[data-testid="stButton"] > button,
div[data-testid="stDialog"] button[data-testid="stBaseButton-secondary"] {
background-color: #FFFFFF !important;
background-image: none !important;
color: #32190F !important;
border: 1.5px solid #D8B98C !important;
border-radius: 14px !important;
font-weight: 600 !important;
font-size: 0.86rem !important;
padding: 0.58rem 0.95rem !important;
opacity: 1 !important;
box-shadow: 0 2px 8px rgba(50, 25, 15, 0.05) !important;
transition: transform 0.16s ease, border-color 0.16s ease, background-color 0.16s ease, color 0.16s ease, box-shadow 0.16s ease !important;
}
section[data-testid="stMain"] div[data-testid="stButton"] > button p,
section[data-testid="stMain"] div[data-testid="stButton"] > button span,
section[data-testid="stMain"] div[data-testid="stButton"] > button div[data-testid="stMarkdownContainer"],
div[data-testid="stDialog"] div[data-testid="stButton"] > button p,
div[data-testid="stDialog"] div[data-testid="stButton"] > button span {
color: #32190F !important;
opacity: 1 !important;
margin: 0 !important;
}
section[data-testid="stMain"] div[data-testid="stButton"] > button:hover,
section[data-testid="stMain"] div[data-testid="stButton"] > button:focus-visible,
section[data-testid="stMain"] button[data-testid="stBaseButton-secondary"]:hover,
section[data-testid="stMain"] button[kind="secondary"]:hover,
div[data-testid="stDialog"] div[data-testid="stButton"] > button:hover,
div[data-testid="stDialog"] button[data-testid="stBaseButton-secondary"]:hover {
background-color: #FFF0DC !important;
color: #32190F !important;
border-color: #C78B4A !important;
transform: translateY(-2px);
box-shadow: 0 8px 20px rgba(50, 25, 15, 0.1) !important;
}
section[data-testid="stMain"] div[data-testid="stButton"] > button:hover p,
section[data-testid="stMain"] div[data-testid="stButton"] > button:hover span,
section[data-testid="stMain"] div[data-testid="stButton"] > button:hover div[data-testid="stMarkdownContainer"],
div[data-testid="stDialog"] div[data-testid="stButton"] > button:hover p,
div[data-testid="stDialog"] div[data-testid="stButton"] > button:hover span {
color: #32190F !important;
opacity: 1 !important;
}
.st-key-welcome_suggestions_grid button,
[class*="st-key-welcome_sug_"] button,
[class*="st-key-welcome_sug_"] button[data-testid="stBaseButton-secondary"],
[class*="st-key-welcome_sug_"] button[kind="secondary"] {
background-color: #FFFFFF !important;
background-image: none !important;
color: #32190F !important;
border: 1.5px solid #D8B98C !important;
border-radius: 16px !important;
min-height: 60px !important;
padding: 0.82rem 1.05rem !important;
margin-bottom: 0.35rem !important;
display: flex !important;
align-items: center !important;
justify-content: flex-start !important;
text-align: left !important;
opacity: 1 !important;
box-shadow: 0 3px 10px rgba(50, 25, 15, 0.05) !important;
transition: background-color 0.18s ease, border-color 0.18s ease, color 0.18s ease, transform 0.18s ease, box-shadow 0.18s ease !important;
}
.st-key-welcome_suggestions_grid button div[data-testid="stMarkdownContainer"],
[class*="st-key-welcome_sug_"] button div[data-testid="stMarkdownContainer"],
[class*="st-key-welcome_sug_"] button p,
[class*="st-key-welcome_sug_"] button span {
color: #32190F !important;
opacity: 1 !important;
font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
font-size: 0.92rem !important;
font-weight: 600 !important;
line-height: 1.4 !important;
margin: 0 !important;
display: flex !important;
align-items: center !important;
justify-content: flex-start !important;
gap: 0.45rem !important;
text-align: left !important;
white-space: normal !important;
}
.st-key-welcome_suggestions_grid button:hover,
.st-key-welcome_suggestions_grid button:focus-visible,
[class*="st-key-welcome_sug_"] button:hover,
[class*="st-key-welcome_sug_"] button:focus-visible,
[class*="st-key-welcome_sug_"] button:active {
background-color: #FFF0DC !important;
color: #32190F !important;
border-color: #C78B4A !important;
transform: translateY(-2px) !important;
box-shadow: 0 8px 20px rgba(50, 25, 15, 0.1) !important;
}
.st-key-welcome_suggestions_grid button:hover div[data-testid="stMarkdownContainer"],
.st-key-welcome_suggestions_grid button:hover p,
.st-key-welcome_suggestions_grid button:hover span,
[class*="st-key-welcome_sug_"] button:hover div[data-testid="stMarkdownContainer"],
[class*="st-key-welcome_sug_"] button:hover p,
[class*="st-key-welcome_sug_"] button:hover span {
color: #32190F !important;
opacity: 1 !important;
}
div[data-testid="stBottom"] {
background: linear-gradient(180deg, rgba(255, 247, 237, 0.3) 0%, rgba(255, 247, 237, 0.97) 28%);
border-top: 1px solid var(--border-warm);
padding-top: 0.55rem;
padding-bottom: 0.7rem;
}
div[data-testid="stBottom"] > div {
background-color: transparent !important;
}
div[data-testid="stChatInput"] {
background-color: var(--soft-white);
border: 1.5px solid rgba(199, 139, 74, 0.6);
border-radius: 18px;
box-shadow: 0 8px 24px rgba(50, 25, 15, 0.09);
transition: border-color 0.18s ease, box-shadow 0.18s ease;
}
div[data-testid="stChatInput"]:focus-within {
border-color: var(--espresso);
box-shadow: 0 0 0 3px rgba(199, 139, 74, 0.26);
}
div[data-testid="stChatInputTextArea"] textarea {
color: var(--text-primary) !important;
background-color: transparent !important;
font-size: 0.94rem !important;
}
div[data-testid="stChatInputTextArea"] textarea::placeholder {
color: var(--text-muted) !important;
opacity: 1 !important;
}
button[data-testid="stChatInputSubmitButton"] {
background-color: var(--espresso) !important;
color: var(--cream) !important;
border-radius: 12px !important;
transition: background-color 0.16s ease, transform 0.15s ease !important;
}
button[data-testid="stChatInputSubmitButton"]:hover:not(:disabled) {
background-color: var(--dark-coffee) !important;
transform: scale(1.03);
}
button[data-testid="stChatInputSubmitButton"]:disabled {
opacity: 0.45 !important;
}
button[data-testid="stChatInputSubmitButton"] svg {
fill: var(--cream) !important;
color: var(--cream) !important;
}
@media (max-width: 1024px) {
section[data-testid="stSidebar"] {
min-width: 255px !important;
max-width: 275px !important;
}
div[data-testid="stChatMessage"]:has(.role-flag-user),
div[data-testid="stChatMessage"]:has(.role-flag-ai) {
max-width: 90% !important;
}
}
@media (max-width: 768px) {
.block-container {
padding-top: 0.6rem;
padding-left: 0.7rem;
padding-right: 0.7rem;
}
.saas-header-sub {
display: none;
}
.welcome-hero {
padding: 1.3rem 0.9rem 1rem 0.9rem;
border-radius: 18px;
}
.welcome-title {
font-size: 1.65rem;
}
section[data-testid="stMain"] div[data-testid="stHorizontalBlock"] {
flex-wrap: wrap !important;
gap: 0.45rem !important;
}
div[data-testid="stChatMessage"]:has(.role-flag-user),
div[data-testid="stChatMessage"]:has(.role-flag-ai) {
max-width: 96% !important;
}
[class*="st-key-welcome_sug_"] button {
min-height: 54px !important;
padding: 0.72rem 0.95rem !important;
width: 100% !important;
}
}
@media (prefers-color-scheme: dark) {
[class*="st-key-welcome_sug_"] button {
background-color: #FFFFFF !important;
color: #32190F !important;
border-color: #D8B98C !important;
opacity: 1 !important;
}
[class*="st-key-welcome_sug_"] button p,
[class*="st-key-welcome_sug_"] button span {
background-color: transparent !important;
color: #32190F !important;
opacity: 1 !important;
}
[class*="st-key-welcome_sug_"] button:hover {
background-color: #FFF0DC !important;
color: #32190F !important;
border-color: #C78B4A !important;
}
[class*="st-key-welcome_sug_"] button:hover p,
[class*="st-key-welcome_sug_"] button:hover span {
background-color: transparent !important;
color: #32190F !important;
}
}
</style>"""


def _render_html(markup: str) -> None:
    """Render HTML cleanly without 4-space indented Markdown code blocks."""
    cleaned = "\n".join(line.strip() for line in markup.splitlines() if line.strip())
    st.markdown(cleaned, unsafe_allow_html=True)


def get_history_store() -> ChatHistoryStore:
    """Return a ChatHistoryStore backed by configured SQLite path or default DB."""
    custom_path = (
        st.session_state.get("history_db_path")
        or os.getenv("BREW_BUDDY_DB_PATH")
        or DEFAULT_DB_PATH
    )
    return ChatHistoryStore(custom_path)


def _clean_session_key(raw: str | None) -> str:
    if not raw:
        return ""
    return raw.strip().strip('"').strip("'")


def _resolve_active_session_credentials() -> tuple[str, str]:
    applied_key = _clean_session_key(st.session_state.get("applied_api_key"))
    typed_key = _clean_session_key(st.session_state.get("session_api_key"))
    if typed_key and typed_key.lower() not in _PLACEHOLDER_KEYS:
        return st.session_state.get("session_provider", "gemini"), typed_key
    if applied_key and applied_key.lower() not in _PLACEHOLDER_KEYS:
        return st.session_state.get("applied_provider", "gemini"), applied_key
    return st.session_state.get("session_provider", "gemini"), ""


def _extract_prompt_and_attachment(raw_prompt: Any) -> tuple[str, str]:
    """Normalize plain-text and ChatInputValue (with optional attached file) inputs."""
    if isinstance(raw_prompt, str):
        return raw_prompt.strip(), ""

    text = str(getattr(raw_prompt, "text", "") or "").strip()
    files = list(getattr(raw_prompt, "files", None) or [])
    attachment_notes: list[str] = []
    display_tags: list[str] = []

    for uploaded in files[:2]:
        name = getattr(uploaded, "name", "attachment.txt")
        display_tags.append(name)
        try:
            raw_bytes = uploaded.getvalue()
            decoded = raw_bytes.decode("utf-8", errors="replace").strip()
            if decoded:
                attachment_notes.append(f"[Attached {name}]:\n{decoded[:1200]}")
        except Exception:
            continue

    combined_query = text
    if attachment_notes:
        joined = "\n\n".join(attachment_notes)
        combined_query = f"{text}\n\n{joined}".strip() if text else joined

    display_text = text
    if display_tags:
        tag_str = ", ".join(f"📎 {n}" for n in display_tags)
        display_text = f"{text}\n\n_{tag_str}_".strip() if text else tag_str

    return combined_query, display_text


def get_sidebar_context() -> dict[str, Any]:
    """Gather safe, non-secret model and knowledge base metadata."""
    dotenv_path = CONFIG_ROOT / ".env"
    if dotenv_path.exists():
        load_dotenv(dotenv_path=dotenv_path, override=True)

    try:
        entries = get_kb_entries()
        kb_error: str | None = None
    except KnowledgeBaseError as exc:
        entries = []
        kb_error = str(exc)

    id_to_topic = {entry["id"]: entry["topic"] for entry in entries}
    core_count = sum(1 for e in entries if e.get("policy_type") == "assignment_core")
    fictional_count = sum(
        1 for e in entries if e.get("policy_type") == "fictional_demo_policy"
    )

    session_provider, session_key = _resolve_active_session_credentials()
    if session_key:
        masked = f"{session_key[:4]}...{session_key[-4:]}" if len(session_key) > 8 else "***"
        model_info = {
            "provider": session_provider,
            "model": DEFAULT_MODELS[session_provider],
            "api_key_status": f"Configured (session {masked})",
            "config_error": None,
        }
    else:
        try:
            settings = load_settings(load_env=False)
            model_info = {
                "provider": settings.provider,
                "model": settings.model,
                "api_key_status": f"Configured (.env {settings.masked_api_key()})",
                "config_error": None,
            }
        except (MissingAPIKeyError, ConfigurationError) as exc:
            raw_provider = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
            provider = raw_provider if raw_provider in DEFAULT_MODELS else "gemini"
            model_env = "GEMINI_MODEL" if provider == "gemini" else "GROQ_MODEL"
            model_name = (
                os.getenv(model_env, DEFAULT_MODELS[provider]).strip()
                or DEFAULT_MODELS[provider]
            )
            model_info = {
                "provider": provider,
                "model": model_name,
                "api_key_status": "Not configured",
                "config_error": str(exc),
            }

    return {
        "kb_entries": entries,
        "kb_total": len(entries),
        "kb_core_count": core_count,
        "kb_fictional_count": fictional_count,
        "id_to_topic": id_to_topic,
        "kb_error": kb_error,
        "model_info": model_info,
    }


def format_friendly_error(exc: Exception) -> str:
    """Translate backend exceptions into clear user-facing errors without secrets."""
    if isinstance(exc, MissingAPIKeyError):
        return (
            "Brew Buddy cannot reach the AI model yet because the API key is missing or still a placeholder. "
            "Add a valid `GEMINI_API_KEY` or `GROQ_API_KEY` in `.env` and try again."
        )
    if isinstance(exc, ConfigurationError):
        return (
            f"Brew Buddy configuration needs attention: {exc} "
            "Please verify `.env` or Settings and retry."
        )
    if isinstance(exc, KnowledgeBaseError):
        return f"Daily Brew's knowledge base could not be loaded: {exc}"
    if isinstance(exc, LLMAPIError):
        return str(exc)
    if isinstance(exc, ValueError):
        return f"Please check your question: {exc}"
    if isinstance(exc, RuntimeError):
        return f"Model dependency issue: {exc}"
    return (
        "Sorry, Brew Buddy ran into an issue contacting the AI provider. "
        "Please check your network or API quota and try again."
    )


def query_brew_buddy(
    question: str, id_to_topic: dict[str, str]
) -> tuple[dict[str, Any] | None, str | None]:
    """Call optimized.py backend and return (assistant_payload, friendly_error)."""
    session_provider, session_key = _resolve_active_session_credentials()

    try:
        if session_key:
            session_settings = Settings(
                provider=session_provider,
                api_key=session_key,
                model=DEFAULT_MODELS[session_provider],
            )
            result = optimized.call_llm(question, settings=session_settings)
        else:
            result = optimized.call_llm(question)
    except Exception as exc:
        return None, format_friendly_error(exc)

    retrieved_ids = list(result.get("retrieved_ids") or [])
    topics = [
        f"{entry_id} · {id_to_topic.get(entry_id, 'KB')}"
        for entry_id in retrieved_ids
    ]

    return {
        "content": result["answer"],
        "timestamp": datetime.now().strftime("%I:%M %p"),
        "topics": topics,
        "safety_flags": list(result.get("safety_flags") or []),
        "input_tokens": result.get("input_tokens"),
        "output_tokens": result.get("output_tokens"),
        "latency": result.get("latency"),
    }, None


def _init_session_state() -> None:
    defaults: dict[str, Any] = {
        "active_conversation_id": None,
        "last_error": None,
        "search_query": "",
        "confirm_clear_all": False,
        "confirm_delete_id": None,
        "copy_open_msg_id": None,
        "copied_msg_id": None,
        "session_provider": "gemini",
        "session_api_key": "",
        "applied_provider": "gemini",
        "applied_api_key": "",
        "connection_status": None,
        "is_processing": False,
        "editing_msg_id": None,
        "failed_question": None,
        "scroll_nonce": 0,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def _render_typing_skeleton(slot: Any, label: str = "Brew Buddy is brewing your answer") -> None:
    """Display an animated typing indicator, loading skeleton, and Stop button inside slot."""
    cleaned = "\n".join(
        line.strip()
        for line in f"""
        <div class="typing-card">
        <div class="typing-header">
        <span>☕ {html.escape(label)}</span>
        <span class="typing-dots"><span></span><span></span><span></span></span>
        </div>
        <div class="skeleton-line" style="width: 92%;"></div>
        <div class="skeleton-line" style="width: 78%;"></div>
        <div class="skeleton-line" style="width: 58%;"></div>
        </div>
        """.splitlines()
        if line.strip()
    )
    with slot.container():
        st.markdown(cleaned, unsafe_allow_html=True)
        st.button("⏹ Stop generating", key=f"stop_gen_{st.session_state.get('scroll_nonce', 0)}")


def _submit_question(
    raw_prompt: Any,
    id_to_topic: dict[str, str],
    store: ChatHistoryStore,
) -> None:
    clean_query, display_text = _extract_prompt_and_attachment(raw_prompt)
    if not clean_query:
        st.session_state["last_error"] = "Please enter a question before sending."
        return
    if st.session_state.get("is_processing"):
        return

    st.session_state["is_processing"] = True
    st.session_state["last_error"] = None
    st.session_state["failed_question"] = None
    st.session_state["editing_msg_id"] = None

    typing_slot = st.empty()
    _render_typing_skeleton(typing_slot)
    try:
        assistant_payload, error_msg = query_brew_buddy(clean_query, id_to_topic)
    finally:
        typing_slot.empty()
        st.session_state["is_processing"] = False

    if error_msg or assistant_payload is None:
        st.session_state["last_error"] = error_msg or "Failed to generate a response."
        st.session_state["failed_question"] = clean_query
        return

    conv_id = st.session_state.get("active_conversation_id")
    if not conv_id or store.get_conversation(conv_id) is None:
        conv = store.create_conversation()
        conv_id = conv["id"]
        st.session_state["active_conversation_id"] = conv_id

    user_time = datetime.now().strftime("%I:%M %p")
    store.add_message(
        conv_id,
        role="user",
        content=display_text or clean_query,
        display_time=user_time,
    )
    store.add_message(
        conv_id,
        role="assistant",
        content=assistant_payload["content"],
        display_time=assistant_payload["timestamp"],
        topics=assistant_payload["topics"],
        safety_flags=assistant_payload["safety_flags"],
        input_tokens=assistant_payload["input_tokens"],
        output_tokens=assistant_payload["output_tokens"],
        latency=assistant_payload["latency"],
    )
    st.session_state["scroll_nonce"] = st.session_state.get("scroll_nonce", 0) + 1


def _edit_and_resend_message(
    conv_id: str,
    msg_id: int,
    new_content: str,
    id_to_topic: dict[str, str],
    store: ChatHistoryStore,
) -> None:
    clean = new_content.strip()
    if not clean:
        st.session_state["last_error"] = "Edited message cannot be empty."
        return
    if st.session_state.get("is_processing"):
        return

    st.session_state["is_processing"] = True
    st.session_state["last_error"] = None
    typing_slot = st.empty()
    _render_typing_skeleton(typing_slot, "Brew Buddy is updating your answer")
    try:
        assistant_payload, error_msg = query_brew_buddy(clean, id_to_topic)
    finally:
        typing_slot.empty()
        st.session_state["is_processing"] = False

    if error_msg or assistant_payload is None:
        st.session_state["last_error"] = error_msg or "Failed to generate updated response."
        return

    store.update_user_message_and_prune_after(conv_id, msg_id, clean)
    store.add_message(
        conv_id,
        role="assistant",
        content=assistant_payload["content"],
        display_time=assistant_payload["timestamp"],
        topics=assistant_payload["topics"],
        safety_flags=assistant_payload["safety_flags"],
        input_tokens=assistant_payload["input_tokens"],
        output_tokens=assistant_payload["output_tokens"],
        latency=assistant_payload["latency"],
    )
    st.session_state["editing_msg_id"] = None
    st.session_state["scroll_nonce"] = st.session_state.get("scroll_nonce", 0) + 1
    st.toast("Message updated", icon="📝")


def _regenerate_last_response(
    conv_id: str, id_to_topic: dict[str, str], store: ChatHistoryStore
) -> None:
    if st.session_state.get("is_processing"):
        return
    messages = store.get_messages(conv_id)
    user_msgs = [m for m in messages if m["role"] == "user"]
    if not user_msgs:
        return

    last_question = user_msgs[-1]["content"]
    st.session_state["is_processing"] = True
    st.session_state["last_error"] = None

    typing_slot = st.empty()
    _render_typing_skeleton(typing_slot, "Brew Buddy is regenerating your answer")
    try:
        assistant_payload, error_msg = query_brew_buddy(last_question, id_to_topic)
    finally:
        typing_slot.empty()
        st.session_state["is_processing"] = False

    if error_msg or assistant_payload is None:
        st.session_state["last_error"] = error_msg or "Failed to regenerate response."
        return

    store.delete_last_assistant_message(conv_id)
    store.add_message(
        conv_id,
        role="assistant",
        content=assistant_payload["content"],
        display_time=assistant_payload["timestamp"],
        topics=assistant_payload["topics"],
        safety_flags=assistant_payload["safety_flags"],
        input_tokens=assistant_payload["input_tokens"],
        output_tokens=assistant_payload["output_tokens"],
        latency=assistant_payload["latency"],
    )
    st.session_state["scroll_nonce"] = st.session_state.get("scroll_nonce", 0) + 1
    st.toast("Response regenerated", icon="🔄")


def _on_delete_conversation(store: ChatHistoryStore, cid: str) -> None:
    store.delete_conversation(cid)
    if st.session_state.get("active_conversation_id") == cid:
        st.session_state["active_conversation_id"] = None
    st.session_state["confirm_delete_id"] = None
    st.toast("Conversation deleted", icon="✅")


def _on_cancel_delete() -> None:
    st.session_state["confirm_delete_id"] = None


def _on_clear_all_conversations(store: ChatHistoryStore) -> None:
    store.clear_all_conversations()
    st.session_state["active_conversation_id"] = None
    st.session_state["confirm_clear_all"] = False
    st.toast("All chat history cleared", icon="🧹")


def _on_cancel_clear_all() -> None:
    st.session_state["confirm_clear_all"] = False


def _render_sidebar(store: ChatHistoryStore) -> None:
    with st.sidebar:
        _render_html(
            f"""
            <div class="sidebar-top-brand">
            {_DAILY_BREW_LOGO_SVG}
            <div>
            <div class="sidebar-brand-name">Daily Brew</div>
            <div class="sidebar-brand-sub">Brew Buddy · AI Concierge</div>
            </div>
            </div>
            """
        )

        if st.button("+ New Chat", key="new_chat_btn", type="primary", use_container_width=True):
            st.session_state["active_conversation_id"] = None
            st.session_state["last_error"] = None
            st.session_state["confirm_delete_id"] = None
            st.rerun()

        search_val = st.text_input(
            "Search history",
            key="search_query",
            placeholder="Search conversations...",
            label_visibility="collapsed",
        )

        conversations = store.list_conversations(search=search_val)
        grouped = store.group_conversations_by_date(conversations)
        active_id = st.session_state.get("active_conversation_id")

        with st.container(key="sidebar_history_scroll", border=False):
            if not conversations:
                st.caption("No conversations yet. Start chatting below!")
            else:
                for group_label, items in grouped.items():
                    _render_html(f'<div class="history-group-label">{html.escape(group_label)}</div>')
                    for conv in items:
                        cid = conv["id"]
                        is_active = cid == active_id
                        row_col, menu_col = st.columns([5.3, 1.0], vertical_alignment="center", gap="small")

                        with row_col:
                            btn_type = "primary" if is_active else "secondary"
                            if st.button(
                                conv["title"],
                                key=f"conv_{cid}",
                                type=btn_type,
                                use_container_width=True,
                            ):
                                st.session_state["active_conversation_id"] = cid
                                st.session_state["last_error"] = None
                                st.session_state["confirm_delete_id"] = None
                                st.rerun()

                        with menu_col:
                            with st.popover("⋯", use_container_width=True):
                                new_title = st.text_input(
                                    "Rename chat",
                                    value=conv["title"],
                                    key=f"rename_input_{cid}",
                                )
                                if st.button("Save Name", key=f"rename_save_{cid}", use_container_width=True):
                                    if new_title.strip():
                                        store.rename_conversation(cid, new_title)
                                        st.toast("Conversation renamed", icon="📝")
                                        st.rerun()

                                if st.session_state.get("confirm_delete_id") == cid:
                                    st.warning("Delete this conversation?")
                                    c1, c2 = st.columns(2)
                                    with c1:
                                        st.button(
                                            "Confirm",
                                            key=f"del_confirm_{cid}",
                                            use_container_width=True,
                                            on_click=_on_delete_conversation,
                                            args=(store, cid),
                                        )
                                    with c2:
                                        st.button(
                                            "Cancel",
                                            key=f"del_cancel_{cid}",
                                            use_container_width=True,
                                            on_click=_on_cancel_delete,
                                        )
                                else:
                                    if st.button("Delete", key=f"del_ask_{cid}", use_container_width=True):
                                        st.session_state["confirm_delete_id"] = cid
                                        st.rerun()

        if conversations:
            if st.session_state.get("confirm_clear_all"):
                st.warning("Clear all saved conversations?")
                ca, cb = st.columns(2)
                with ca:
                    st.button(
                        "Confirm Clear",
                        key="confirm_clear_all_btn",
                        use_container_width=True,
                        on_click=_on_clear_all_conversations,
                        args=(store,),
                    )
                with cb:
                    st.button(
                        "Cancel",
                        key="cancel_clear_all_btn",
                        use_container_width=True,
                        on_click=_on_cancel_clear_all,
                    )
            else:
                if st.button("🗑 Clear All History", key="clear_all_ask_btn", use_container_width=True):
                    st.session_state["confirm_clear_all"] = True
                    st.rerun()

        _render_html(
            """
            <div class="sidebar-profile-card">
            <div class="sidebar-profile-avatar">DB</div>
            <div>
            <div class="sidebar-profile-name">Daily Brew Workspace</div>
            <div class="sidebar-profile-role">Customer Support · Live AI</div>
            </div>
            </div>
            """
        )


def _render_compact_header() -> None:
    _render_html(
        f"""
        <div class="saas-header-bar">
        <div class="saas-header-left">
        {_BREW_BUDDY_AVATAR_SVG}
        <div style="min-width:0;">
        <div class="saas-header-title">Brew Buddy</div>
        <div class="saas-header-sub">Daily Brew AI Concierge · Brewing, Storage &amp; Order Support</div>
        </div>
        </div>
        <span class="status-pill"><span class="status-dot"></span> Online</span>
        </div>
        """
    )


def _render_welcome_screen(id_to_topic: dict[str, str], store: ChatHistoryStore) -> None:
    _render_html(
        f"""
        <div class="welcome-hero">
        {_WELCOME_CUP_SVG}
        <span class="welcome-badge">Daily Brew · Always Fresh &amp; Grounded</span>
        <h1 class="welcome-title">Brew Buddy ☕</h1>
        <p class="welcome-sub">Your Daily Brew Assistant</p>
        <p class="welcome-prompt">Hello! How can I help you today?</p>
        </div>
        """
    )

    with st.container(key="welcome_suggestions_grid"):
        c1, c2 = st.columns(2, gap="medium")
        for idx, (icon, question, subtitle) in enumerate(WELCOME_SUGGESTIONS):
            col = c1 if idx % 2 == 0 else c2
            with col:
                if st.button(
                    f"{icon}  {question}",
                    key=f"welcome_sug_{idx}",
                    help=subtitle,
                    use_container_width=True,
                ):
                    _submit_question(question, id_to_topic, store)
                    st.rerun()


def _render_conversation_messages(
    conv_id: str,
    messages: list[dict[str, Any]],
    id_to_topic: dict[str, str],
    store: ChatHistoryStore,
) -> None:
    last_assistant_idx = max(
        (i for i, m in enumerate(messages) if m["role"] == "assistant"),
        default=-1,
    )

    for idx, msg in enumerate(messages):
        msg_id = msg["id"]
        role = msg["role"]
        ts = html.escape(msg.get("timestamp") or "")

        if role == "user":
            with st.chat_message("user", avatar="🧑"):
                _render_html('<div class="role-flag-user"></div>')
                if st.session_state.get("editing_msg_id") == msg_id:
                    edited_text = st.text_area(
                        "Edit message",
                        value=msg["content"],
                        key=f"edit_input_{msg_id}",
                        label_visibility="collapsed",
                        height=90,
                    )
                    with st.container(key=f"edit_actions_{msg_id}", horizontal=True, gap="small"):
                        if st.button("Save & Resend", key=f"edit_save_{msg_id}", type="primary"):
                            _edit_and_resend_message(conv_id, msg_id, edited_text, id_to_topic, store)
                            st.rerun()
                        if st.button("Cancel", key=f"edit_cancel_{msg_id}"):
                            st.session_state["editing_msg_id"] = None
                            st.rerun()
                else:
                    st.markdown(msg["content"])
                _render_html(f'<div class="msg-time">You · {ts}</div>')

            if st.session_state.get("editing_msg_id") != msg_id:
                with st.container(key=f"user_edit_bar_{msg_id}", horizontal=True, gap="small"):
                    if st.button("✏️", key=f"edit_{msg_id}", help="Edit message"):
                        st.session_state["editing_msg_id"] = msg_id
                        st.rerun()
            continue

        with st.chat_message("assistant", avatar="☕"):
            _render_html('<div class="role-flag-ai"></div>')
            st.markdown(msg["content"])
            _render_html(f'<div class="msg-time">Brew Buddy · {ts}</div>')

            feedback = msg.get("feedback")
            is_copied = st.session_state.get("copy_open_msg_id") == msg_id

            with st.container(key=f"ai_toolbar_{msg_id}", horizontal=True, gap="small"):
                copy_label = "📋 ✓" if is_copied else "📋"
                if st.button(
                    copy_label,
                    key=f"copy_{msg_id}",
                    help="Copied!" if is_copied else "Copy response",
                    type="primary" if is_copied else "secondary",
                ):
                    st.session_state["copy_open_msg_id"] = None if is_copied else msg_id
                    st.session_state["copied_msg_id"] = None if is_copied else msg_id
                    if not is_copied:
                        st.toast("Response copied to clipboard", icon="📋")
                    st.rerun()

                if st.button(
                    "👍 ✓" if feedback == "helpful" else "👍",
                    key=f"up_{msg_id}",
                    help="Helpful response",
                    type="primary" if feedback == "helpful" else "secondary",
                ):
                    new_fb = None if feedback == "helpful" else "helpful"
                    store.set_message_feedback(msg_id, new_fb)
                    st.toast("Marked helpful" if new_fb else "Feedback cleared", icon="👍")
                    st.rerun()

                if st.button(
                    "👎 ✓" if feedback == "not_helpful" else "👎",
                    key=f"down_{msg_id}",
                    help="Not helpful",
                    type="primary" if feedback == "not_helpful" else "secondary",
                ):
                    new_fb = None if feedback == "not_helpful" else "not_helpful"
                    store.set_message_feedback(msg_id, new_fb)
                    st.toast("Feedback noted" if new_fb else "Feedback cleared", icon="👎")
                    st.rerun()

                if idx == last_assistant_idx:
                    if st.button("↻", key=f"regen_{msg_id}", help="Regenerate response"):
                        _regenerate_last_response(conv_id, id_to_topic, store)
                        st.rerun()

            if is_copied:
                st.code(msg["content"], language=None)
                if st.session_state.get("copied_msg_id") == msg_id:
                    st.session_state["copied_msg_id"] = None
                    encoded = json.dumps(msg["content"])
                    components.html(
                        f"<script>navigator.clipboard && navigator.clipboard.writeText({encoded}).catch(()=>{{}});</script>",
                        height=0,
                    )


def _scroll_to_latest() -> None:
    nonce = st.session_state.get("scroll_nonce", 0)
    if nonce <= 0:
        return
    components.html(
        f"""
        <script data-nonce="{nonce}">
        const doc = window.parent.document;
        const container = doc.querySelector('[data-testid="stAppViewContainer"]');
        if (container) {{
            container.scrollTo({{ top: container.scrollHeight, behavior: 'smooth' }});
        }}
        </script>
        """,
        height=0,
    )


def main() -> None:
    """Render the Daily Brew - Brew Buddy SaaS Streamlit app."""
    st.set_page_config(
        page_title="Brew Buddy | Daily Brew",
        page_icon="☕",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _render_html(CUSTOM_CSS)

    _init_session_state()
    store = get_history_store()
    ctx = get_sidebar_context()
    _render_sidebar(store)

    active_conv_id = st.session_state.get("active_conversation_id")
    active_conv = store.get_conversation(active_conv_id) if active_conv_id else None
    if active_conv_id and active_conv is None:
        st.session_state["active_conversation_id"] = None
        active_conv_id = None

    _render_compact_header()

    if ctx["model_info"]["config_error"]:
        st.warning(
            "API key not configured yet. Add `GEMINI_API_KEY` or `GROQ_API_KEY` to `.env` to enable live AI responses."
        )

    messages = store.get_messages(active_conv_id) if active_conv_id else []
    if not messages:
        _render_welcome_screen(ctx["id_to_topic"], store)
    else:
        _render_conversation_messages(active_conv_id, messages, ctx["id_to_topic"], store)

    if st.session_state.get("last_error"):
        st.error(st.session_state["last_error"])
        if st.session_state.get("failed_question"):
            with st.container(key="retry_failed_bar", horizontal=True, gap="small"):
                if st.button("↻ Retry message", key="retry_failed_btn"):
                    failed_q = st.session_state.get("failed_question") or ""
                    _submit_question(failed_q, ctx["id_to_topic"], store)
                    st.rerun()
                if st.button("Dismiss", key="dismiss_error_btn"):
                    st.session_state["last_error"] = None
                    st.session_state["failed_question"] = None
                    st.rerun()

    _scroll_to_latest()

    prompt = st.chat_input(
        "Message Brew Buddy...",
        key="chat_question_input",
        disabled=bool(st.session_state.get("is_processing")),
    )
    if prompt is not None:
        _submit_question(prompt, ctx["id_to_topic"], store)
        st.rerun()


if __name__ == "__main__":
    main()
