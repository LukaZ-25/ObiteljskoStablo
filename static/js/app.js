window.ObiteljskoApp = {
    chart: null,
    f3EditTree: null,
    isFullNetwork: false,
    fullNetwork: null
};

fetch('/api/tree')
    .then(odgovor => odgovor.json())
    .then(podaci => {
        if (podaci.length === 0) {
            podaci = [{
                "id": "1",
                "data": { "first name": "Početna", "last name": "Osoba", "gender": "M" },
                "rels": { "parents": [], "spouses": [], "children": [] }
            }];
        }

        const chart = f3.createChart('#FamilyChart', podaci);
        // 1. Spremamo referencu na karticu u varijablu f3Card
        const f3Card = chart.setCardHtml()
            .setCardDisplay([["first name", "last name"], ["birth year", "death year"]]);

        // 2. Uključujemo bočni panel za uređivanje i biramo polja u formi
        const f3EditTree = chart.editTree()
         .fixed(true)
         .setFields([
             { type: "text", label: "Ime", id: "first name" },
             { type: "text", label: "Prezime", id: "last name" },
             { type: "text", label: "Djevojačko / prijašnje prezime", id: "maiden name" },
             { type: "text", label: "Datum ili godina rođenja", id: "birth year" },
             { type: "text", label: "Datum ili godina smrti", id: "death year" },
             { type: "textarea", label: "Bilješke (mjesta, životopis...)", id: "notes" }
         ])
         .setEditFirst(true);

        f3EditTree.setEdit();
        f3EditTree.setOnChange(() => {
            const azuriraniPodaci = f3EditTree.exportData();
            fetch('/api/tree/sync', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(azuriraniPodaci)
            })
            .then(odgovor => odgovor.json())
            .then(rezultat => console.log("Spremljeno u bazu:", rezultat))
            .catch(greska => console.error("Greška pri spremanju:", greska));
        });


        // 3. Povezujemo klik na karticu tako da otvori formu za tu osobu
        let trenutnoOtvorenaOsoba = null;

        f3Card.setOnCardClick((e, d) => {
            trenutnoOtvorenaOsoba = d.data;
            f3EditTree.open(d);
            f3Card.onCardClickDefault(e, d);
        });

        document.addEventListener('click', (e) => {
            const btn = e.target.closest('button');
            if (!btn) return;

            const jeDeleteGumb = btn.classList.contains('f3-delete-btn') || btn.textContent.trim().toLowerCase() === 'delete';
            if (jeDeleteGumb && btn.closest('.f3-form-cont') && trenutnoOtvorenaOsoba) {
                const punoIme = `${trenutnoOtvorenaOsoba.data["first name"] || ""} ${trenutnoOtvorenaOsoba.data["last name"] || ""}`.trim();
                const djecaIds = trenutnoOtvorenaOsoba.rels?.children || [];

                let poruka = `Sigurno želite obrisati osobu: ${punoIme}?`;

                if (djecaIds.length > 0) {
                    const svoStablo = f3EditTree.exportData();
                    const imenaDjece = djecaIds.map(cid => {
                        const dijete = svoStablo.find(p => p.id === cid);
                        return dijete ? `${dijete.data["first name"]} ${dijete.data["last name"]}`.trim() : cid;
                    });
                    poruka += `\n\nNapomena: Ova osoba ima djecu (${imenaDjece.join(', ')}) koja će ostati bez ovog roditelja.`;
                }

                if (!confirm(poruka)) {
                    e.stopImmediatePropagation();
                    e.preventDefault();
                }
            }
        }, true);

        chart.updateTree({ initial: true });
        window.ObiteljskoApp.chart = chart;
        window.ObiteljskoApp.f3EditTree = f3EditTree;


    })
    .catch(greska => console.error("Greška pri dohvaćanju stabla:", greska));
let cijelaMrezaAktivna = false;
const btnSwitch = document.getElementById('ModeSwitch');
const divEditor = document.getElementById('FamilyChart');
const divFull = document.getElementById('FullNetwork');
const btnCenterTree = document.getElementById('CenterTreeBtn');
const treeLegend = document.getElementById('TreeLegend');
const btnToggleDetails = document.getElementById('ToggleDetailsBtn');
const detailDrawer = document.getElementById('PersonDetailDrawer');
const drawerTitle = document.getElementById('DrawerTitle');
const drawerContent = document.getElementById('DrawerContent');
const btnCloseDrawer = document.getElementById('CloseDrawerBtn');
let pregledDetaljaAktivan = false;


btnSwitch.addEventListener('click', () => {
    cijelaMrezaAktivna = !cijelaMrezaAktivna;
    window.ObiteljskoApp.isFullNetwork = cijelaMrezaAktivna;
    if (cijelaMrezaAktivna) {
        pregledDetaljaAktivan = false;
        btnToggleDetails.textContent = 'Pregled detalja: ISKLJUČENO';
        btnToggleDetails.className = 'toolbar-btn btn-slate';
        btnToggleDetails.style.display = 'inline-block';
        divFull.classList.remove('details-mode');
        detailDrawer.style.display = 'none';
        btnCenterTree.style.display = 'inline-block';
        treeLegend.style.display = 'block';
        divEditor.style.display = 'none';
        divFull.style.display = 'block';
        btnSwitch.textContent = 'Natrag na Editor (dodavanje/uređivanje)';
        nacrtajCijeluMrezu();
    } else {
        btnToggleDetails.style.display = 'none';
        detailDrawer.style.display = 'none';
        btnCenterTree.style.display = 'none';
        treeLegend.style.display = 'none';
        divFull.style.display = 'none';
        divEditor.style.display = 'block';
        btnSwitch.textContent = 'Prikaži cijelu mrežu (svi srodnici)';
        location.reload();
    }
});


function nacrtajCijeluMrezu() {
    fetch('/api/full-tree')
        .then(r => r.json())
        .then(data => {
            const persons = data.persons;
            const partnerships = data.partnerships;
            const pos = data.positions;
            const dims = data.dimensions || {};
            divFull.innerHTML = '';

            if (!persons.length) return;

            const cardW = dims.card_w || 160;
            const cardH = dims.card_h || 64;

            // Kreiranje SVG platna sa zoom/pan podrškom
            const width = divFull.clientWidth;
            const height = divFull.clientHeight;
            const svg = d3.select('#FullNetwork').append('svg')
                .attr('width', width)
                .attr('height', height);

            const gMain = svg.append('g');

            const zoom = d3.zoom()
                .scaleExtent([0.1, 2.5])
                .on('zoom', (event) => gMain.attr('transform', event.transform));

            svg.call(zoom);
            svg.call(zoom.transform, d3.zoomIdentity.translate(width / 2, 80).scale(0.85));
            window.ObiteljskoApp.fullNetwork = { svg, zoom, pos, cardW, cardH, width, height };

            // 1. Crtanje linija braka/partnerstva (ako je između para druga kartica, linija ide ispod kartica)
            partnerships.forEach(pt => {
                const a = pos[pt.person1_id];
                const b = pos[pt.person2_id];
                if (!a || !b) return;

                const leftP = a.x <= b.x ? a : b;
                const rightP = a.x <= b.x ? b : a;
                const x1 = leftP.x + cardW / 2;
                const y1 = leftP.y + cardH / 2;
                const x2 = rightP.x + cardW / 2;
                const y2 = rightP.y + cardH / 2;

                // Provjera stoji li između partnera neka treća kartica u istom redu
                const imaKarticuIzmedu = Math.abs(leftP.y - rightP.y) < 5 && persons.some(p => {
                    const pPos = pos[p.id];
                    if (!pPos) return false;
                    return Math.abs(pPos.y - leftP.y) < 5 && pPos.x > leftP.x + 5 && pPos.x < rightP.x - 5;
                });

                if (!imaKarticuIzmedu) {
                    gMain.append('line')
                        .attr('x1', x1).attr('y1', y1)
                        .attr('x2', x2).attr('y2', y2)
                        .attr('stroke', '#f59e0b')
                        .attr('stroke-width', 2.5);
                } else {
                    const dropY = leftP.y + cardH + 7;
                    const dPath = `M ${x1} ${leftP.y + cardH} L ${x1} ${dropY} L ${x2} ${dropY} L ${x2} ${rightP.y + cardH}`;
                    gMain.append('path')
                        .attr('d', dPath)
                        .attr('fill', 'none')
                        .attr('stroke', '#f59e0b')
                        .attr('stroke-width', 2.2);
                }
            });

            // 2. Crtanje linija roditelj -> dijete (pametne trake po generaciji bez preklapanja)
            const obitelji = {};
            persons.forEach(child => {
                if (!child.father_id && !child.mother_id) return;
                const kljuc = `${child.father_id || 'none'}_${child.mother_id || 'none'}`;
                if (!obitelji[kljuc]) {
                    obitelji[kljuc] = {
                        father_id: child.father_id,
                        mother_id: child.mother_id,
                        children: []
                    };
                }
                obitelji[kljuc].children.push(child);
            });

            // Grupiramo obitelji po Y-redu roditelja i dodjeljujemo im slobodne horizontalne trake
            const obiteljiPoRedu = {};
            Object.values(obitelji).forEach(ob => {
                const fPos = ob.father_id ? pos[ob.father_id] : null;
                const mPos = ob.mother_id ? pos[ob.mother_id] : null;
                if (!fPos && !mPos) return;

                const basePos = fPos || mPos;
                const rowKey = Math.round(basePos.y);

                let startX, startY;
                if (fPos && mPos) {
                    // Ako je između roditelja druga kartica (npr. 2. ili 3. žena), krećemo s donje spojnice braka
                    const razmakX = Math.abs(fPos.x - mPos.x);
                    startX = (fPos.x + mPos.x + cardW) / 2;
                    startY = razmakX > cardW + 40 ? basePos.y + cardH + 7 : basePos.y + cardH / 2;
                } else {
                    startX = basePos.x + cardW / 2;
                    startY = basePos.y + cardH;
                }

                const sveX = [startX];
                ob.children.forEach(c => {
                    if (pos[c.id]) sveX.push(pos[c.id].x + cardW / 2);
                });

                if (!obiteljiPoRedu[rowKey]) obiteljiPoRedu[rowKey] = [];
                obiteljiPoRedu[rowKey].push({
                    ob,
                    baseY: basePos.y,
                    startX,
                    startY,
                    minX: Math.min(...sveX),
                    maxX: Math.max(...sveX)
                });
            });

            Object.values(obiteljiPoRedu).forEach(listaObitelji => {
                // Sortiramo obitelji slijeva nadesno radi uredne dodjele traka
                listaObitelji.sort((a, b) => a.minX - b.minX);
                const trake = []; // svaka traka pamti zauzete [minX, maxX] intervale

                listaObitelji.forEach(item => {
                    let odabranaTraka = 0;
                    while (true) {
                        const zauzeti = trake[odabranaTraka] || [];
                        const sudar = zauzeti.some(([zMin, zMax]) => !(item.maxX + 10 < zMin || item.minX - 10 > zMax));
                        if (!sudar) {
                            if (!trake[odabranaTraka]) trake[odabranaTraka] = [];
                            trake[odabranaTraka].push([item.minX, item.maxX]);
                            break;
                        }
                        odabranaTraka++;
                    }

                    const grananjeY = item.baseY + cardH + 20 + odabranaTraka * 10;

                    // Okomita crta od roditelja do horizontalne sabirnice
                    gMain.append('line')
                        .attr('x1', item.startX).attr('y1', item.startY)
                        .attr('x2', item.startX).attr('y2', grananjeY)
                        .attr('stroke', '#94a3b8').attr('stroke-width', 1.5);

                    // Horizontalna sabirnica obitelji
                    gMain.append('line')
                        .attr('x1', item.minX).attr('y1', grananjeY)
                        .attr('x2', item.maxX).attr('y2', grananjeY)
                        .attr('stroke', '#94a3b8').attr('stroke-width', 1.5);

                    // Okomite crte prema svakom djetetu
                    item.ob.children.forEach(c => {
                        const cPos = pos[c.id];
                        if (!cPos) return;
                        const endX = cPos.x + cardW / 2;
                        gMain.append('line')
                            .attr('x1', endX).attr('y1', grananjeY)
                            .attr('x2', endX).attr('y2', cPos.y)
                            .attr('stroke', '#94a3b8').attr('stroke-width', 1.5);
                    });
                });
            });


            // 3. Crtanje kartica osoba
            const cards = gMain.selectAll('.person-card')
                .data(persons)
                .enter()
                .append('g')
                .attr('class', 'person-card')
                .attr('transform', d => `translate(${pos[d.id].x}, ${pos[d.id].y})`)
                .on('click', (event, d) => {
                    if (!pregledDetaljaAktivan) return;
                    event.stopPropagation();
                    prikaziDetaljeOsobe(d, persons, partnerships);
                });

            cards.append('rect')
                .attr('width', cardW)
                .attr('height', cardH)
                .attr('rx', 8)
                .attr('fill', d => d.gender === 'F' ? '#3b2434' : '#1e2f44')
                .attr('stroke', d => d.gender === 'F' ? '#ec4899' : '#3b82f6')
                .attr('stroke-width', 2)
                .attr('data-person-id', d => d.id);

            cards.append('text')
                .attr('x', cardW / 2)
                .attr('y', d => d.maiden_name ? 22 : 28)
                .attr('text-anchor', 'middle')
                .attr('fill', '#ffffff')
                .attr('font-family', 'sans-serif')
                .attr('font-size', '12.5px')
                .attr('font-weight', 'bold')
                .text(d => `${d.first_name} ${d.last_name || ''}`.trim());

            cards.append('text')
                .attr('x', cardW / 2)
                .attr('y', 39)
                .attr('text-anchor', 'middle')
                .attr('fill', '#f472b6')
                .attr('font-family', 'sans-serif')
                .attr('font-size', '11px')
                .attr('font-style', 'italic')
                .text(d => d.maiden_name ? `(rođ. ${d.maiden_name})` : '');

            cards.append('text')
                .attr('x', cardW / 2)
                .attr('y', d => d.maiden_name ? 58 : 50)
                .attr('text-anchor', 'middle')
                .attr('fill', '#cbd5e1')
                .attr('font-family', 'sans-serif')
                .attr('font-size', '11px')
                .text(d => {
                    if (!d.birth_year && !d.death_year) return '';
                    return `${d.birth_year || '?'} – ${d.death_year || ''}`;
                });
        });
    btnCenterTree.click();
}

// Ručni uvoz (.db) baze podataka
const btnDbImport = document.getElementById('DbImportBtn');
const inputDbFile = document.getElementById('DbFileInput');

btnDbImport.addEventListener('click', () => {
    inputDbFile.value = '';
    inputDbFile.click();
});

inputDbFile.addEventListener('change', () => {
    const file = inputDbFile.files[0];
    if (!file) return;

    const potvrda = confirm(
        `Sigurno želite učitati bazu "${file.name}"?\n\nTrenutna baza bit će automatski spremljena u mapu backups/ prije zamjene.`
    );
    if (!potvrda) return;

    const formData = new FormData();
    formData.append('file', file);

    fetch('/api/import/db', {
        method: 'POST',
        body: formData
    })
    .then(async odgovor => {
        const podaci = await odgovor.json();
        if (!odgovor.ok) {
            throw new Error(podaci.error || 'Greška pri uvozu baze.');
        }
        alert(`Baza je uspješno učitana (ukupno osoba: ${podaci.imported}).`);
        location.reload();
    })
    .catch(greska => {
        alert(`Uvoz nije uspio: ${greska.message}`);
        console.error('Greška pri uvozu baze:', greska);
    });
    // Prikaz naziva trenutno aktivne baze podataka u gornjoj traci
    const activeDbBadge = document.getElementById('ActiveDbBadge');
    if (activeDbBadge) {
        fetch('/api/active-db')
            .then(r => r.json())
            .then(data => {
                if (data.active_db) {
                    activeDbBadge.textContent = `Baza: ${data.active_db}`;
                }
            })
            .catch(() => {});
    }
});

// Centriranje i prilagodba zooma za cijelo stablo
btnCenterTree.addEventListener('click', () => {
    const fn = window.ObiteljskoApp?.fullNetwork;
    if (!fn || !fn.pos) return;

    const coords = Object.values(fn.pos);
    if (!coords.length) return;

    const minX = Math.min(...coords.map(p => p.x));
    const maxX = Math.max(...coords.map(p => p.x + fn.cardW));
    const minY = Math.min(...coords.map(p => p.y));
    const maxY = Math.max(...coords.map(p => p.y + fn.cardH));

    const treeW = maxX - minX;
    const treeH = maxY - minY;
    const padding = 80;

    const scale = Math.min(
        1.1,
        (fn.width - padding * 2) / Math.max(treeW, 1),
        (fn.height - padding * 2) / Math.max(treeH, 1)
    );

    const centerX = (minX + maxX) / 2;
    const centerY = (minY + maxY) / 2;
    const translateX = fn.width / 2 - centerX * scale;
    const translateY = fn.height / 2 - centerY * scale + 20;

    fn.svg.transition()
        .duration(600)
        .call(fn.zoom.transform, d3.zoomIdentity.translate(translateX, translateY).scale(scale));
});

// Toggle za pregled detalja osobe u Cijeloj mreži
btnToggleDetails.addEventListener('click', () => {
    pregledDetaljaAktivan = !pregledDetaljaAktivan;
    if (pregledDetaljaAktivan) {
        btnToggleDetails.textContent = 'Pregled detalja: UKLJUČEN';
        btnToggleDetails.classList.add('btn-toggle-on');
        d3.selectAll('#FullNetwork .person-card').style('cursor', 'pointer');
    } else {
        btnToggleDetails.textContent = 'Pregled detalja: ISKLJUČEN';
        btnToggleDetails.classList.remove('btn-toggle-on');
        detailDrawer.style.display = 'none';
        d3.selectAll('#FullNetwork .person-card').style('cursor', 'default');
    }
});

btnCloseDrawer.addEventListener('click', () => {
    detailDrawer.style.display = 'none';
});

function prikaziDetaljeOsobe(osoba, sveOsobe, svaPartnerstva) {
    const mapOsoba = {};
    sveOsobe.forEach(o => mapOsoba[o.id] = o);

    const punoIme = `${osoba.first_name || ''} ${osoba.last_name || ''}`.trim();
    const maidenHtml = osoba.maiden_name ? `<div class="detail-maiden">rođ. ${osoba.maiden_name}</div>` : '';

    const otac = osoba.father_id && mapOsoba[osoba.father_id]
        ? `${mapOsoba[osoba.father_id].first_name} ${mapOsoba[osoba.father_id].last_name || ''}`.trim()
        : 'Nepoznato';
    const majka = osoba.mother_id && mapOsoba[osoba.mother_id]
        ? `${mapOsoba[osoba.mother_id].first_name} ${mapOsoba[osoba.mother_id].last_name || ''}`.trim()
        : 'Nepoznato';

    const partnerIds = svaPartnerstva
        .filter(pt => pt.person1_id === osoba.id || pt.person2_id === osoba.id)
        .map(pt => pt.person1_id === osoba.id ? pt.person2_id : pt.person1_id);
    const partneriImena = partnerIds
        .map(id => mapOsoba[id] ? `${mapOsoba[id].first_name} ${mapOsoba[id].last_name || ''}`.trim() : null)
        .filter(Boolean);

    const djecaImena = sveOsobe
        .filter(c => c.father_id === osoba.id || c.mother_id === osoba.id)
        .map(c => `${c.first_name} ${c.last_name || ''}`.trim());

    if (drawerTitle) {
        drawerTitle.textContent = punoIme;
    }

    drawerContent.innerHTML = `
        ${!drawerTitle ? `<h3>${punoIme}</h3>` : ''}
        ${maidenHtml}
        <div class="detail-row"><span class="detail-label">Spol</span>${osoba.gender === 'F' ? 'Žensko' : 'Muško'}</div>
        <div class="detail-row"><span class="detail-label">Rođenje</span>${osoba.birth_year || '—'}</div>
        <div class="detail-row"><span class="detail-label">Smrt</span>${osoba.death_year || '—'}</div>
        <div class="detail-row"><span class="detail-label">Roditelji</span>Otac: ${otac}<br>Majka: ${majka}</div>
        <div class="detail-row"><span class="detail-label">Partner(i)</span>${partneriImena.length ? partneriImena.join(', ') : '—'}</div>
        <div class="detail-row"><span class="detail-label">Djeca</span>${djecaImena.length ? djecaImena.join(', ') : '—'}</div>
        <div class="detail-row"><span class="detail-label">Bilješke</span><div class="detail-notes">${osoba.notes || 'Nema bilješki.'}</div></div>
    `;

    detailDrawer.style.display = 'block';
}
