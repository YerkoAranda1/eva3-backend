// El refresh queda en la sesión Django del servidor; el navegador obtiene
// un access de corta duración y lo envía como Bearer a la API REST.
async function apiFetch(url, options = {}) {
    const auth = await fetch('/web/access/', {cache: 'no-store', credentials: 'same-origin'});
    if (!auth.ok) return auth;
    const {access} = await auth.json();
    const headers = new Headers(options.headers || {});
    headers.set('Authorization', 'Bearer ' + access);
    return fetch(url, {...options, headers, credentials: 'same-origin'});
}
