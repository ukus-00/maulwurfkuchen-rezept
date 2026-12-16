// Verbindung zur Supabase-Datenbank für die Sterne-Bewertungen.
// Beide Werte findest du in Supabase unter "Connect" (oder Project Settings -> API Keys).
// Ersetze nur den Text zwischen den Anführungszeichen. Die Anführungszeichen bleiben stehen!
// Der "publishable" Schlüssel darf öffentlich sein. Den "secret" Schlüssel NIEMALS hier eintragen!
window.SUPABASE_URL = "https://oplbfxgnqrdlcgelvxmt.supabase.co";
window.SUPABASE_KEY = "sb_publishable_uVIWaBWEVltfE_9pa1fqfg_7SNIB_4O";

// Rezept-Chatbot "Maulwurf" / "Mole": erst auf true setzen, wenn die Edge Function
// "maulwurf-chat" bei Supabase eingerichtet ist (Anleitung: werkzeuge/maulwurf-chat.md).
window.MAULWURF_CHAT = false;
