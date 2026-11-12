// Redirects www.<domain> to <domain> with a 301, keeping the path and query, so search engines and shared links
// see one copy of each page. No domain is written here: it only drops a leading "www.".
// Deployed on its own (see wrangler.toml in this folder); the site itself is ../wrangler.toml.
export default {
  fetch(request) {
    const url = new URL(request.url);
    url.hostname = url.hostname.replace(/^www\./, "");
    return Response.redirect(url.toString(), 301);
  },
};
