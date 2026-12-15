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

  // 3. E-Mail zusammenbauen.
  const sterne = "★".repeat(b.sterne) + "☆".repeat(5 - b.sterne);
  const kommentar = b.kommentar?.trim()
    ? `<blockquote style="border-left:3px solid #ccc;margin:0;padding-left:12px">${sicher(b.kommentar.trim())}</blockquote>`
    : "<p><em>Kein Kommentar.</em></p>";
  const zeit = new Date(b.erstellt_am).toLocaleString("de-DE", { timeZone: "Europe/Berlin" });

  const html = `
    <h2 style="margin:0 0 8px">Neue Bewertung für den Maulwurfkuchen</h2>
    <p style="font-size:24px;margin:0 0 8px;color:#e0a800">${sterne}</p>
    ${kommentar}
    <p style="color:#777;font-size:13px">${zeit} · Sprache: ${sicher(b.sprache ?? "?")} · Nr. ${b.id}</p>`;

  // 4. Über die Resend-API verschicken.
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
