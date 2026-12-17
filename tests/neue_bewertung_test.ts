// Tests für die Edge Function "neue-bewertung" (Mail an Nico bei neuer Bewertung).
// Läuft ohne Internet: Deno.serve und fetch (Resend) werden durch Attrappen ersetzt.
// Aufruf:  deno test --allow-env tests/neue_bewertung_test.ts
// (Wird auch automatisch von tests/test_mail_funktion.py gestartet.)

type Handler = (req: Request) => Promise<Response>;

let handler: Handler | undefined;
// Statt einen echten Server zu starten, merken wir uns nur die Funktion.
Object.defineProperty(Deno, "serve", {
  value: (h: Handler) => {
    handler = h;
    return {};
  },
  configurable: true,
  writable: true,
});

type Gesendet = { url: string; headers: Headers; body: Record<string, unknown> };
let gesendet: Gesendet[] = [];
let resendStatus = 200;
// Attrappe für das Mail-Kontingent in der Datenbank (rpc/mail_kontingent).
let kontingentAufrufe: Gesendet[] = [];
let kontingentAntwort: unknown = [{ letzte_stunde: 1, letzter_tag: 1 }];
let kontingentStatus = 200;
globalThis.fetch = (async (url: string | URL, init?: RequestInit) => {
  if (String(url).includes("/rest/v1/rpc/mail_kontingent")) {
    kontingentAufrufe.push({ url: String(url), headers: new Headers(init?.headers), body: JSON.parse(String(init?.body)) });
    return new Response(JSON.stringify(kontingentAntwort), { status: kontingentStatus });
  }
  gesendet.push({
    url: String(url),
    headers: new Headers(init?.headers),
    body: JSON.parse(String(init?.body)),
  });
  return new Response(resendStatus === 200 ? "{}" : "kaputt", { status: resendStatus });
}) as typeof fetch;

Deno.env.set("WEBHOOK_GEHEIMNIS", "test-geheimnis");
Deno.env.set("RESEND_API_KEY", "re_test");
Deno.env.set("MAIL_AN", "nico@example.org");
Deno.env.set("SUPABASE_URL", "https://projekt.supabase.co/");
Deno.env.set("SUPABASE_SERVICE_ROLE_KEY", "service-test");

const { MAILS_PRO_STUNDE, MAILS_PRO_TAG } = await import("../supabase/functions/neue-bewertung/index.ts");

function anfrage(daten: unknown, geheimnis: string | null = "test-geheimnis"): Request {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (geheimnis !== null) headers["x-webhook-geheimnis"] = geheimnis;
  return new Request("http://localhost/neue-bewertung", {
    method: "POST",
    headers,
    body: typeof daten === "string" ? daten : JSON.stringify(daten),
  });
}

function bewertung(sterne: number, kommentar: string | null = null) {
  return {
    type: "INSERT",
    table: "bewertungen",
    record: { id: 7, erstellt_am: "2026-12-12T18:00:00Z", sterne, kommentar, sprache: "de" },
  };
}

function gleich(ist: unknown, soll: unknown, text = "") {
  if (ist !== soll) throw new Error(`${text} erwartet ${JSON.stringify(soll)}, bekommen ${JSON.stringify(ist)}`);
}

function vorher() {
  gesendet = [];
  resendStatus = 200;
  kontingentAufrufe = [];
  kontingentAntwort = [{ letzte_stunde: 1, letzter_tag: 1 }];
  kontingentStatus = 200;
}

function stumm<T>(f: () => Promise<T>): Promise<T> {
  const fehler = console.error, warnung = console.warn;
  console.error = () => {};
  console.warn = () => {};
  return f().finally(() => {
    console.error = fehler;
    console.warn = warnung;
  });
}

Deno.test("ohne Geheimnis wird abgelehnt und keine Mail verschickt", async () => {
  vorher();
  const antwort = await handler!(anfrage(bewertung(5), null));
  gleich(antwort.status, 401);
  gleich(gesendet.length, 0);
});

Deno.test("falsches Geheimnis wird abgelehnt", async () => {
  vorher();
  const antwort = await handler!(anfrage(bewertung(5), "falsch"));
  gleich(antwort.status, 401);
  gleich(gesendet.length, 0);
});

Deno.test("kaputte Anfrage ergibt Fehler 400", async () => {
  vorher();
  const antwort = await handler!(anfrage("{kein json"));
  gleich(antwort.status, 400);
  gleich(gesendet.length, 0);
});

Deno.test("Löschen oder andere Tabellen lösen keine Mail aus", async () => {
  vorher();
  const loeschen = await handler!(anfrage({ ...bewertung(3), type: "DELETE" }));
  const andere = await handler!(anfrage({ ...bewertung(3), table: "admins" }));
  gleich(loeschen.status, 200);
  gleich(andere.status, 200);
  gleich(gesendet.length, 0);
});

Deno.test("neue Bewertung schickt Mail an Nico über Resend", async () => {
  vorher();
  const antwort = await handler!(anfrage(bewertung(4, "  Sehr lecker!  ")));
  gleich(antwort.status, 200);
  gleich(gesendet.length, 1);
  const mail = gesendet[0];
  gleich(mail.url, "https://api.resend.com/emails");
  gleich(mail.headers.get("Authorization"), "Bearer re_test");
  gleich(JSON.stringify(mail.body.to), JSON.stringify(["nico@example.org"]));
  gleich(mail.body.subject, "4 Sterne für den Maulwurfkuchen");
  const html = String(mail.body.html);
  if (!html.includes("★★★★☆")) throw new Error("Sterne fehlen in der Mail");
  if (!html.includes("Sehr lecker!")) throw new Error("Kommentar fehlt in der Mail");
});

Deno.test("ein Stern heißt 'Stern', ohne Kommentar steht 'Kein Kommentar'", async () => {
  vorher();
  await handler!(anfrage(bewertung(1, "   ")));
  gleich(gesendet[0].body.subject, "1 Stern für den Maulwurfkuchen");
  if (!String(gesendet[0].body.html).includes("Kein Kommentar")) throw new Error("Hinweis fehlt");
});

Deno.test("HTML im Kommentar wird entschärft", async () => {
  vorher();
  await handler!(anfrage(bewertung(5, '<script>alert("x")</script>')));
  const html = String(gesendet[0].body.html);
  if (html.includes("<script>")) throw new Error("HTML aus dem Kommentar landet ungefiltert in der Mail");
  if (!html.includes("&lt;script&gt;")) throw new Error("Kommentar fehlt");
});

Deno.test("Fehler bei Resend wird gemeldet (502)", async () => {
  vorher();
  resendStatus = 500;
  const fehler = console.error;
  console.error = () => {};
  try {
    const antwort = await handler!(anfrage(bewertung(5)));
    gleich(antwort.status, 502);
  } finally {
    console.error = fehler;
  }
});

Deno.test("Mail-Kontingent wird mit dem Service-Schlüssel abgefragt", async () => {
  vorher();
  await handler!(anfrage(bewertung(5)));
  gleich(kontingentAufrufe.length, 1);
  gleich(kontingentAufrufe[0].url, "https://projekt.supabase.co/rest/v1/rpc/mail_kontingent");
  gleich(kontingentAufrufe[0].headers.get("apikey"), "service-test");
  gleich(kontingentAufrufe[0].headers.get("Authorization"), "Bearer service-test");
  gleich(gesendet.length, 1);
});

Deno.test("neuer Secret-Key (sb_secret_...) geht nur als apikey mit", async () => {
  vorher();
  Deno.env.set("SUPABASE_SECRET_KEYS", JSON.stringify({ default: "sb_secret_test" }));
  try {
    await handler!(anfrage(bewertung(5)));
  } finally {
    Deno.env.delete("SUPABASE_SECRET_KEYS");
  }
  gleich(kontingentAufrufe[0].headers.get("apikey"), "sb_secret_test");
  gleich(kontingentAufrufe[0].headers.get("Authorization"), null);
});

Deno.test("ohne Geheimnis wird auch das Kontingent nicht angefasst", async () => {
  vorher();
  await handler!(anfrage(bewertung(5), null));
  gleich(kontingentAufrufe.length, 0);
});

Deno.test("über dem Stunden-Limit wird keine Mail mehr verschickt", async () => {
  vorher();
  kontingentAntwort = [{ letzte_stunde: MAILS_PRO_STUNDE + 1, letzter_tag: MAILS_PRO_STUNDE + 1 }];
  const antwort = await stumm(() => handler!(anfrage(bewertung(5))));
  gleich(antwort.status, 200);
  gleich(gesendet.length, 0);
});

Deno.test("über dem Tages-Limit wird keine Mail mehr verschickt", async () => {
  vorher();
  kontingentAntwort = [{ letzte_stunde: 1, letzter_tag: MAILS_PRO_TAG + 1 }];
  await stumm(() => handler!(anfrage(bewertung(5))));
  gleich(gesendet.length, 0);
});

Deno.test("die letzte erlaubte Mail sagt, dass das Limit erreicht ist", async () => {
  vorher();
  kontingentAntwort = [{ letzte_stunde: MAILS_PRO_STUNDE, letzter_tag: MAILS_PRO_STUNDE }];
  await handler!(anfrage(bewertung(5)));
  gleich(gesendet.length, 1);
  const html = String(gesendet[0].body.html);
  if (!html.includes("Mail-Limit erreicht")) throw new Error("Hinweis auf Mail-Limit fehlt");
  if (!html.includes("diese Stunde")) throw new Error("Zeitraum fehlt");
});

Deno.test("unter dem Limit steht kein Hinweis in der Mail", async () => {
  vorher();
  await handler!(anfrage(bewertung(5)));
  if (String(gesendet[0].body.html).includes("Mail-Limit")) throw new Error("Hinweis zu früh");
});

Deno.test("ist die Datenbank nicht erreichbar, bremst der Ersatz-Zähler trotzdem", async () => {
  vorher();
  kontingentStatus = 500;
  let verschickt = 0;
  await stumm(async () => {
    for (let i = 0; i < MAILS_PRO_STUNDE + 20; i++) {
      gesendet = [];
      await handler!(anfrage(bewertung(5)));
      verschickt += gesendet.length;
    }
  });
  if (verschickt > MAILS_PRO_STUNDE) throw new Error(`${verschickt} Mails trotz Limit ${MAILS_PRO_STUNDE}`);
  if (verschickt === 0) throw new Error("gar keine Mail verschickt");
});
