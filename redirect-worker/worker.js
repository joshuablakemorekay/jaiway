// Forwards the old addresses, thaibridge-ai.smoald.com and
// thaibridge.smoald.com, to the app's current home. It lives here, on
// Cloudflare, because Render's free plan only allows two custom addresses
// and those are better spent on live sites.
//
// Page visits get a permanent 301, so Google moves its listing across.
// Anything else (a form post, or a Stripe webhook still pointed at an old
// address) is passed straight through to the new address instead of being
// redirected, because Stripe does not follow redirects. The method, headers
// and body travel unchanged, so Stripe's signature still checks out.
const NEW_ORIGIN = 'https://jaiway.smoald.com';

export default {
  async fetch(request) {
    const url = new URL(request.url);
    const target = NEW_ORIGIN + url.pathname + url.search;
    if (['GET', 'HEAD'].includes(request.method)) {
      return Response.redirect(target, 301);
    }
    return fetch(new Request(target, request));
  },
};
