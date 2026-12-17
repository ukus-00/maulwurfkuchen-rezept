// Edge Function "neue-bewertung"
// Wird von einem Supabase Database Webhook aufgerufen, sobald in der Tabelle
// "bewertungen" eine neue Zeile landet, und schickt Nico eine E-Mail über Resend.
//
// Benötigte Secrets (Supabase -> Edge Functions -> Secrets):
//   RESEND_API_KEY     – API-Schlüssel von resend.com (beginnt mit "re_")
//   MAIL_AN            – deine E-Mail-Adresse (die, mit der du bei Resend angemeldet bist)
//   WEBHOOK_GEHEIMNIS  – ein langes Zufallswort, das auch im Webhook als Header steht
// Optional:
//   MAIL_VON           – Absender, Standard: "Maulwurfkuchen <onboarding@resend.dev>"
// Automatisch von Supabase gesetzt (nichts zu tun):
//   SUPABASE_URL und SUPABASE_SECRET_KEYS (bzw. bei älteren Projekten SUPABASE_SERVICE_ROLE_KEY)
//   – damit fragt die Funktion das Mail-Kontingent ab

// Mail-Limit: Höchstens so viele Mails pro Stunde bzw. pro 24 Stunden, egal wie viele
// Bewertungen ankommen. Alle Bewertungen landen trotzdem in der Datenbank und im Admin-Bereich.
export const MAILS_PRO_STUNDE = 10;
export const MAILS_PRO_TAG = 30;

// So sieht die Nachricht aus, die der Database Webhook schickt.
type WebhookNachricht = {
  type: "INSERT" | "UPDATE" | "DELETE";
  table: string;
  record: {
    id: number;
    erstellt_am: string;
    sterne: number;
    kommentar: string | null;
    sprache: string | null;
  } | null;
};

// Ersatz-Zähler, falls die Datenbank-Abfrage nicht klappt (z. B. supabase-tempolimit.sql
// noch nicht ausgeführt). Gilt nur, solange diese Funktion im Speicher bleibt, ist also
// ungenauer, verhindert aber trotzdem eine Mail-Flut.
const ersatzZeiten: number[] = [];
function ersatzKontingent(): { stunde: number; tag: number } {
  const jetzt = Date.now();
  while (ersatzZeiten.length && ersatzZeiten[0] < jetzt - 24 * 3600_000) ersatzZeiten.shift();
  ersatzZeiten.push(jetzt);
  return {
    stunde: ersatzZeiten.filter((t) => t > jetzt - 3600_000).length,
    tag: ersatzZeiten.length,
  };
}

// Fragt die Datenbank (Funktion mail_kontingent aus supabase-tempolimit.sql), die wievielte
// Mail das in der letzten Stunde und den letzten 24 Stunden wäre.
function geheimerSchluessel(): string | undefined {
  try {
    const neu = JSON.parse(Deno.env.get("SUPABASE_SECRET_KEYS") ?? "{}");
    if (typeof neu?.default === "string" && neu.default) return neu.default;
  } catch {
    // ungültiges JSON: auf den alten Schlüssel ausweichen
  }
  return Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") || undefined;
}

async function kontingent(): Promise<{ stunde: number; tag: number }> {
  const url = Deno.env.get("SUPABASE_URL");
  const schluessel = geheimerSchluessel();
  if (url && schluessel) {
    try {
      const kopf: Record<string, string> = { apikey: schluessel, "Content-Type": "application/json" };
      // Alte Schlüssel (JWT) müssen zusätzlich als Bearer mit, neue (sb_secret_...) nicht.
      if (!schluessel.startsWith("sb_")) kopf["Authorization"] = `Bearer ${schluessel}`;
      const antwort = await fetch(`${url.replace(/\/$/, "")}/rest/v1/rpc/mail_kontingent`, {
        method: "POST",
        headers: kopf,
        body: "{}",
      });
      if (antwort.ok) {
        const zeilen = await antwort.json();
        const z = Array.isArray(zeilen) ? zeilen[0] : zeilen;
        const stunde = Number(z?.letzte_stunde), tag = Number(z?.letzter_tag);
        if (Number.isFinite(stunde) && Number.isFinite(tag)) return { stunde, tag };
      }
      console.error("Mail-Kontingent: unerwartete Antwort", antwort.status);
    } catch (fehler) {
      console.error("Mail-Kontingent nicht erreichbar", fehler);
    }
  }
  return ersatzKontingent();
}

// Sonderzeichen entschärfen, damit ein Kommentar kein HTML in die Mail schmuggeln kann.
function sicher(text: string): string {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

Deno.serve(async (req) => {
  // 1. Nur Aufrufe mit dem richtigen Geheimnis annehmen. Die Adresse der Funktion
  //    ist öffentlich, ohne diese Prüfung könnte jeder dir Mails auslösen.
  const geheimnis = Deno.env.get("WEBHOOK_GEHEIMNIS");
  if (!geheimnis || req.headers.get("x-webhook-geheimnis") !== geheimnis) {
    return new Response("Nicht erlaubt", { status: 401 });
  }

  // 2. Nachricht vom Webhook lesen.
  let nachricht: WebhookNachricht;
  try {
    nachricht = await req.json();
  } catch {
    return new Response("Ungültige Anfrage", { status: 400 });
  }
  const b = nachricht.record;
  if (nachricht.type !== "INSERT" || nachricht.table !== "bewertungen" || !b) {
    return new Response("Ignoriert", { status: 200 });
  }

  // 3. Mail-Limit prüfen. Ist es erreicht, wird keine Mail verschickt.
  const k = await kontingent();
  if (k.stunde > MAILS_PRO_STUNDE || k.tag > MAILS_PRO_TAG) {
    console.warn("Mail-Limit erreicht, keine Mail für Bewertung", b.id);
    return new Response("Mail-Limit erreicht", { status: 200 });
  }
  const letzteMail = k.stunde === MAILS_PRO_STUNDE || k.tag === MAILS_PRO_TAG;
  const hinweis = letzteMail
    ? `<p style="background:#fff3cd;padding:8px 12px;border-radius:6px"><strong>Mail-Limit erreicht:</strong>
       Das ist die letzte Mail für ${k.tag === MAILS_PRO_TAG ? "heute" : "diese Stunde"}. Weitere Bewertungen
       werden gespeichert, aber nicht gemailt. Du siehst sie im Admin-Bereich.</p>`
    : "";

  // 4. E-Mail zusammenbauen.
  const sterne = "★".repeat(b.sterne) + "☆".repeat(5 - b.sterne);
  const kommentar = b.kommentar?.trim()
    ? `<blockquote style="border-left:3px solid #ccc;margin:0;padding-left:12px">${sicher(b.kommentar.trim())}</blockquote>`
    : "<p><em>Kein Kommentar.</em></p>";
  const zeit = new Date(b.erstellt_am).toLocaleString("de-DE", { timeZone: "Europe/Berlin" });

  const html = `
    <h2 style="margin:0 0 8px">Neue Bewertung für den Maulwurfkuchen</h2>
    <p style="font-size:24px;margin:0 0 8px;color:#e0a800">${sterne}</p>
    ${kommentar}
    <p style="color:#777;font-size:13px">${zeit} · Sprache: ${sicher(b.sprache ?? "?")} · Nr. ${b.id}</p>
    ${hinweis}`;

  // 5. Über die Resend-API verschicken.
  const antwort = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: {
      "Authorization": `Bearer ${Deno.env.get("RESEND_API_KEY")}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      from: Deno.env.get("MAIL_VON") ?? "Maulwurfkuchen <onboarding@resend.dev>",
      to: [Deno.env.get("MAIL_AN")],
      subject: `${b.sterne} ${b.sterne === 1 ? "Stern" : "Sterne"} für den Maulwurfkuchen`,
      html,
    }),
  });

  if (!antwort.ok) {
    // Steht dann unter Edge Functions -> neue-bewertung -> Logs.
    console.error("Resend-Fehler", antwort.status, await antwort.text());
    return new Response("Mail konnte nicht gesendet werden", { status: 502 });
  }
  return new Response("Mail gesendet", { status: 200 });
});
