(function () {
    const searchInput = document.getElementById('SearchInput');
    const searchResults = document.getElementById('SearchResults');
    if (!searchInput || !searchResults) return;

    let cachedPersons = [];

    function ucitajOsobeZaPretragu() {
        fetch('/api/persons')
            .then(r => r.json())
            .then(data => {
                cachedPersons = Array.isArray(data) ? data : [];
            })
            .catch(err => console.error('Greška pri dohvaćanju popisa osoba za pretragu:', err));
    }

    // Učitavamo popis pri pokretanju i osvježavamo čim korisnik klikne u polje za pretragu
    ucitajOsobeZaPretragu();
    searchInput.addEventListener('focus', ucitajOsobeZaPretragu);

    function normalizirajTekst(tekst) {
        return (tekst || '')
            .toString()
            .toLowerCase()
            .normalize('NFD')
            .replace(/[\u0300-\u036f]/g, '');
    }

    searchInput.addEventListener('input', () => {
        const upit = normalizirajTekst(searchInput.value.trim());
        searchResults.innerHTML = '';

        if (!upit) {
            searchResults.style.display = 'none';
            return;
        }

        const pogodci = cachedPersons.filter(p => {
            const punoIme = normalizirajTekst(`${p.first_name || ''} ${p.last_name || ''} ${p.maiden_name || ''}`);
            const godine = normalizirajTekst(`${p.birth_year || ''} ${p.death_year || ''}`);
            const biljeske = normalizirajTekst(p.notes || '');
            return punoIme.includes(upit) || godine.includes(upit) || biljeske.includes(upit);
        }).slice(0, 15);


        if (pogodci.length === 0) {
            searchResults.innerHTML = '<div class="search-item" style="color:#94a3b8; cursor:default;">Nema rezultata</div>';
            searchResults.style.display = 'block';
            return;
        }

        pogodci.forEach(p => {
            const item = document.createElement('div');
            item.className = 'search-item';

            const maiden = p.maiden_name ? ` (rođ. ${p.maiden_name})` : '';
            const punoIme = `${p.first_name || ''} ${p.last_name || ''}${maiden}`.trim();
            const raspon = (p.birth_year || p.death_year)
                ? `(${p.birth_year || '?'} – ${p.death_year || ''})`
                : '';

            item.innerHTML = `${punoIme} <small>${raspon}</small>`;
            item.addEventListener('click', () => {
                odaberiOsobuIzPretrage(String(p.id));
                searchResults.style.display = 'none';
                searchInput.value = punoIme;
            });

            searchResults.appendChild(item);
        });

        searchResults.style.display = 'block';
    });

    // Zatvaranje padajućeg izbornika klikom izvan pretrage
    document.addEventListener('click', (e) => {
        if (!e.target.closest('#SearchContainer')) {
            searchResults.style.display = 'none';
        }
    });

    function odaberiOsobuIzPretrage(personId) {
        const app = window.ObiteljskoApp;
        if (!app) return;

        // 1. Ako smo u prikazu Cijele mreže: glatki zoom + kratki 2.5s puls kartice
        if (app.isFullNetwork && app.fullNetwork) {
            const fn = app.fullNetwork;
            const pPos = fn.pos[personId];
            if (!pPos) return;

            const scale = 1.15;
            const targetX = fn.width / 2 - (pPos.x + fn.cardW / 2) * scale;
            const targetY = fn.height / 2 - (pPos.y + fn.cardH / 2) * scale;

            fn.svg.transition()
                .duration(650)
                .call(fn.zoom.transform, d3.zoomIdentity.translate(targetX, targetY).scale(scale));

            const rect = document.querySelector(`#FullNetwork rect[data-person-id="${personId}"]`);
            if (rect) {
                rect.classList.remove('card-pulse');
                void rect.offsetWidth; // reset animacije ako kliknemo dvaput zaredom
                rect.classList.add('card-pulse');
                setTimeout(() => {
                    rect.classList.remove('card-pulse');
                }, 2500);
            }
            return;
        }

        // 2. Ako smo u Editoru: prebacujemo fokus stabla na traženu osobu
        if (app.chart) {
            app.chart.updateMainId(personId);
            app.chart.updateTree();
        }
    }
})();
