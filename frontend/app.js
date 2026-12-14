const results = document.querySelector('#results');
const collection = document.querySelector('#collection');
const status = document.querySelector('#status');
const collectionStatus = document.querySelector('#collection-status');
let saved = new Set();
let searchCards = [];
async function api(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'Une erreur est survenue');
  return data;
}
function render(container, cards, isCollection) {
  container.replaceChildren();
  for (const card of cards) {
    const article = document.createElement('article'); article.className = 'card';
    const art = document.createElement(card.image_url ? 'img' : 'div'); art.className = 'art';
    if (card.image_url && (card.image_url.startsWith('https://upload.wikimedia.org/') || card.image_url.startsWith('https://thumb.wikimedia.org/'))) { art.src = card.image_url; art.alt = ''; art.loading = 'lazy'; }
    else { art.classList.add('placeholder'); art.textContent = 'W'; }
    const body = document.createElement('div'); body.className = 'card-content';
    const title = document.createElement('h3'); title.textContent = card.title;
    const desc = document.createElement('p'); desc.textContent = card.description || 'Article Wikipédia';
    const link = document.createElement('a'); link.href = card.article_url; link.target = '_blank'; link.rel = 'noopener noreferrer'; link.textContent = 'Voir l’article ↗';
    const button = document.createElement('button'); button.type = 'button';
    const already = saved.has(card.page_id);
    button.textContent = isCollection ? 'Retirer' : already ? 'Dans la collection' : 'Ajouter à ma collection';
    button.disabled = !isCollection && already;
    button.addEventListener('click', async () => {
      button.disabled = true;
      try {
        await api(isCollection ? `/api/cards/${card.page_id}` : '/api/cards', isCollection ? {method:'DELETE'} : {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(card)});
        await loadCollection();
      } catch (error) { collectionStatus.textContent = error.message; button.disabled = false; }
    });
    body.append(title, desc, link, button); article.append(art, body); container.append(article);
  }
}
async function loadCollection() {
  try {
    const cards = await api('/api/cards'); saved = new Set(cards.map(card => card.page_id));
    document.querySelector('#count').textContent = `${cards.length} carte${cards.length === 1 ? '' : 's'}`;
    collectionStatus.textContent = cards.length ? '' : 'Votre collection est vide. Recherchez un article pour commencer.';
    render(collection, cards, true); render(results, searchCards, false);
  } catch (error) { collectionStatus.textContent = error.message; throw error; }
}
document.querySelector('#search-form').addEventListener('submit', async event => {
  event.preventDefault(); const q = document.querySelector('#query').value.trim();
  if (!q) return; status.textContent = 'Recherche en cours…'; results.replaceChildren();
  try { searchCards = await api(`/api/search?q=${encodeURIComponent(q)}`); render(results, searchCards, false); status.textContent = searchCards.length ? `${searchCards.length} résultat(s)` : 'Aucun résultat.'; }
  catch (error) { status.textContent = error.message; }
});
loadCollection().catch(() => {});
