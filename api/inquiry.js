const nodemailer = require('nodemailer');

const rooms = new Set([
  'Super Deluxe', 'Sea Side Deluxe', 'Executive Deluxe',
  'Garden Facing', 'AC Double Bed Room'
]);

function respond(res, status, success) {
  res.statusCode = status;
  res.setHeader('Content-Type', 'application/json');
  res.end(JSON.stringify({ success }));
}

module.exports = async function inquiry(req, res) {
  if (req.method !== 'POST') return respond(res, 405, false);
  let body = req.body;
  try {
    if (typeof body === 'string') body = JSON.parse(body);
    if (!body) {
      const chunks = [];
      for await (const chunk of req) chunks.push(chunk);
      body = JSON.parse(Buffer.concat(chunks).toString());
    }
  } catch (_) {
    return respond(res, 400, false);
  }
  if (!body || typeof body !== 'object' || Array.isArray(body)) return respond(res, 400, false);
  const field = (key, max) => typeof body?.[key] === 'string'
    ? body[key].trim().slice(0, max) : '';
  const name = field('name', 120);
  const phone = field('phone', 30);
  const email = field('email', 254);
  const room = field('room', 80);
  const checkIn = field('checkIn', 10);
  const checkOut = field('checkOut', 10);
  const adults = Number(body.adults);
  const children = Number(body.children);
  if (!name || !phone || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) ||
      !rooms.has(room) || !/^\d{4}-\d{2}-\d{2}$/.test(checkIn) ||
      !/^\d{4}-\d{2}-\d{2}$/.test(checkOut) || checkOut <= checkIn ||
      !Number.isInteger(adults) || adults < 1 || adults > 10 ||
      !Number.isInteger(children) || children < 0 || children > 10) {
    return respond(res, 400, false);
  }
  const { SMTP_HOST, SMTP_PORT, SMTP_SECURE, SMTP_USER, SMTP_PASS, EMAIL_FROM, ADMIN_EMAIL } = process.env;
  if (!SMTP_HOST || !SMTP_USER || !SMTP_PASS || !EMAIL_FROM || !ADMIN_EMAIL) {
    console.error('[Inquiry email] Missing email settings.');
    return respond(res, 503, false);
  }
  try {
    const transporter = nodemailer.createTransport({
      host: SMTP_HOST,
      port: Number(SMTP_PORT || 465),
      secure: SMTP_SECURE !== 'false',
      auth: { user: SMTP_USER, pass: SMTP_PASS.replace(/\s/g, '') }
    });
    await transporter.sendMail({
      from: EMAIL_FROM,
      to: ADMIN_EMAIL,
      replyTo: email,
      subject: `Room enquiry — ${room}`,
      text: [
        'New room enquiry', '', `Room: ${room}`, `Name: ${name}`,
        `Phone: ${phone}`, `Email: ${email}`, `Check in: ${checkIn}`,
        `Check out: ${checkOut}`, `Adults: ${adults}`, `Children: ${children}`
      ].join('\n')
    });
    return respond(res, 200, true);
  } catch (error) {
    console.error('[Inquiry email] Send failed', {
      code: error.code || 'UNKNOWN',
      responseCode: error.responseCode || null
    });
    return respond(res, 502, false);
  }
};
