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
            .setFields(["first name", "last name", "birth year", "death year"])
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

    })
    .catch(greska => console.error("Greška pri dohvaćanju stabla:", greska));
let cijelaMrezaAktivna = false;
const btnSwitch = document.getElementById('ModeSwitch');
const divEditor = document.getElementById('FamilyChart');
const divFull = document.getElementById('FullNetwork');

btnSwitch.addEventListener('click', () => {
    cijelaMrezaAktivna = !cijelaMrezaAktivna;
    if (cijelaMrezaAktivna) {
        divEditor.style.display = 'none';
        divFull.style.display = 'block';
        btnSwitch.textContent = 'Natrag na Editor (dodavanje/uređivanje)';
        nacrtajCijeluMrezu();
    } else {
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
            divFull.innerHTML = '';

            if (!persons.length) return;

            // Dimenzije kartica i razmaci
            const cardW = 160, cardH = 64, gapX = 36, partnerGap = 16, rowH = 150;

            // Grupiranje osoba po generacijama
            const byGen = {};
            persons.forEach(p => {
                const g = p.generation;
                if (!byGen[g]) byGen[g] = [];
                byGen[g].push(p);
            });

            // Mapa partnera kako bismo parove smjestili jedne pokraj drugih
            const partnerMap = {};
            partnerships.forEach(pt => {
                if (!partnerMap[pt.person1_id]) partnerMap[pt.person1_id] = [];
                if (!partnerMap[pt.person2_id]) partnerMap[pt.person2_id] = [];
                partnerMap[pt.person1_id].push(pt.person2_id);
                partnerMap[pt.person2_id].push(pt.person1_id);
            });

            // Računanje X i Y koordinata po principu podstabala (kao u editoru, bez preklapanja)
            const pos = {};
            const personMap = {};
            persons.forEach(p => personMap[p.id] = p);

            // Grupiramo djecu po paru roditelja (ili samohranom roditelju)
            const childrenByParentKey = {};
            persons.forEach(p => {
                if (p.father_id || p.mother_id) {
                    const key = `${p.father_id || ''}_${p.mother_id || ''}`;
                    if (!childrenByParentKey[key]) childrenByParentKey[key] = [];
                    childrenByParentKey[key].push(p);
                }
            });

            const placed = new Set();

            // Pomoćna funkcija: vraća par (ili samca) kao jednu obiteljsku jedinicu
            function getUnit(p) {
                const partners = (partnerMap[p.id] || [])
                    .map(id => personMap[id])
                    .filter(x => x && !placed.has(x.id));
                return [p, ...partners];
            }

            // Rekurzivno mjeri širinu cijele grane ispod neke osobe/para
            function measureUnit(p, visitedMeasure) {
                const unit = getUnit(p).filter(u => !visitedMeasure.has(u.id));
                unit.forEach(u => visitedMeasure.add(u.id));

                const unitW = unit.length * cardW + (unit.length - 1) * partnerGap;

                // Pronađi svu djecu članova ove jedinice
                const kids = [];
                persons.forEach(child => {
                    if (visitedMeasure.has(child.id)) return;
                    const isChild = unit.some(u => child.father_id === u.id || child.mother_id === u.id);
                    if (isChild) kids.push(child);
                });

                kids.sort((a, b) => (a.birth_year || 9999) - (b.birth_year || 9999));

                if (kids.length === 0) {
                    return { unit, kids: [], width: unitW };
                }

                const kidTrees = [];
                let kidsTotalW = 0;
                kids.forEach(k => {
                    if (!visitedMeasure.has(k.id)) {
                        const kt = measureUnit(k, visitedMeasure);
                        kidTrees.push(kt);
                        kidsTotalW += kt.width;
                    }
                });
                if (kidTrees.length > 1) {
                    kidsTotalW += (kidTrees.length - 1) * gapX;
                }

                return {
                    unit,
                    kids: kidTrees,
                    width: Math.max(unitW, kidsTotalW)
                };
            }

            // Postavlja X i Y koordinate: roditelji idu točno iznad sredine svoje djece
            function layoutTree(tree, leftX) {
                const unitW = tree.unit.length * cardW + (tree.unit.length - 1) * partnerGap;

                if (tree.kids.length === 0) {
                    let cx = leftX + (tree.width - unitW) / 2;
                    tree.unit.forEach(u => {
                        pos[u.id] = { x: cx, y: u.generation * rowH, person: u };
                        placed.add(u.id);
                        cx += cardW + partnerGap;
                    });
                    return;
                }

                // Prvo postavimo svu djecu unutar dodijeljene širine
                let kidsTotalW = tree.kids.reduce((sum, kt) => sum + kt.width, 0) + (tree.kids.length - 1) * gapX;
                let kidStartX = leftX + (tree.width - kidsTotalW) / 2;

                tree.kids.forEach(kt => {
                    layoutTree(kt, kidStartX);
                    kidStartX += kt.width + gapX;
                });

                // Sredina djece određuje točnu poziciju roditelja (jedinac = ravno okomito dolje!)
                const firstKidUnit = tree.kids[0].unit;
                const lastKidUnit = tree.kids[tree.kids.length - 1].unit;
                const firstKidX = pos[firstKidUnit[0].id].x;
                const lastKidLastMember = lastKidUnit[lastKidUnit.length - 1];
                const lastKidRightX = pos[lastKidLastMember.id].x + cardW;
                const kidsCenterX = (firstKidX + lastKidRightX) / 2;

                let parentStartX = kidsCenterX - unitW / 2;
                tree.unit.forEach(u => {
                    pos[u.id] = { x: parentStartX, y: u.generation * rowH, person: u };
                    placed.add(u.id);
                    parentStartX += cardW + partnerGap;
                });
            }

            // Krećemo od osoba iz najstarije generacije (koje nemaju roditelje u bazi)
            const roots = persons
                .filter(p => !p.father_id && !p.mother_id)
                .sort((a, b) => a.generation - b.generation || (a.birth_year || 9999) - (b.birth_year || 9999));

            const visitedMeasure = new Set();
            const forest = [];
            roots.forEach(r => {
                if (!visitedMeasure.has(r.id)) {
                    forest.push(measureUnit(r, visitedMeasure));
                }
            });

            // Za svaki slučaj ako je ostao neki nepovezani čvor
            persons.forEach(p => {
                if (!visitedMeasure.has(p.id)) {
                    forest.push(measureUnit(p, visitedMeasure));
                }
            });

            let totalForestW = forest.reduce((s, t) => s + t.width, 0) + Math.max(0, forest.length - 1) * (gapX * 1.5);
            let currentForestX = -totalForestW / 2;
            forest.forEach(tree => {
                layoutTree(tree, currentForestX);
                currentForestX += tree.width + gapX * 1.5;
            });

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

            // 1. Crtanje linija braka/partnerstva
            partnerships.forEach(pt => {
                const a = pos[pt.person1_id];
                const b = pos[pt.person2_id];
                if (!a || !b) return;
                gMain.append('line')
                    .attr('x1', a.x + cardW / 2)
                    .attr('y1', a.y + cardH / 2)
                    .attr('x2', b.x + cardW / 2)
                    .attr('y2', b.y + cardH / 2)
                    .attr('stroke', '#f59e0b')
                    .attr('stroke-width', 2.5);
            });

            // 2. Crtanje linija roditelj -> dijete (svaka obitelj ima svoj jedinstveni pomak visine)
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

            Object.values(obitelji).forEach((ob, idx) => {
                const fPos = ob.father_id ? pos[ob.father_id] : null;
                const mPos = ob.mother_id ? pos[ob.mother_id] : null;
                if (!fPos && !mPos) return;

                let startX, startY;
                if (fPos && mPos) {
                    startX = (fPos.x + mPos.x + cardW) / 2;
                    startY = fPos.y + cardH / 2;
                } else {
                    const single = fPos || mPos;
                    startX = single.x + cardW / 2;
                    startY = single.y + cardH;
                }

                // Svaka obitelj dobiva vlastiti jedinstveni razmak grane (da se linije rođaka nikad ne spoje!)
                const jedinsveniPomak = 22 + (idx % 6) * 8;
                const grananjeY = (fPos || mPos).y + cardH + jedinsveniPomak;

                // Okomita crta od roditelja do njihove vlastite horizontalne sabirnice
                gMain.append('line')
                    .attr('x1', startX).attr('y1', startY)
                    .attr('x2', startX).attr('y2', grananjeY)
                    .attr('stroke', '#94a3b8').attr('stroke-width', 1.5);

                // Raspon X koordinata njihove djece (i samog roditelja)
                const sveX = [startX];
                ob.children.forEach(c => {
                    if (pos[c.id]) sveX.push(pos[c.id].x + cardW / 2);
                });
                const minX = Math.min(...sveX);
                const maxX = Math.max(...sveX);

                // Horizontalna crta samo iznad djece te obitelji
                gMain.append('line')
                    .attr('x1', minX).attr('y1', grananjeY)
                    .attr('x2', maxX).attr('y2', grananjeY)
                    .attr('stroke', '#94a3b8').attr('stroke-width', 1.5);

                // Okomite crte prema svakom djetetu te obitelji
                ob.children.forEach(c => {
                    const cPos = pos[c.id];
                    if (!cPos) return;
                    const endX = cPos.x + cardW / 2;
                    gMain.append('line')
                        .attr('x1', endX).attr('y1', grananjeY)
                        .attr('x2', endX).attr('y2', cPos.y)
                        .attr('stroke', '#94a3b8').attr('stroke-width', 1.5);
                });
            });


            // 3. Crtanje kartica osoba
            const cards = gMain.selectAll('.person-card')
                .data(persons)
                .enter()
                .append('g')
                .attr('transform', d => `translate(${pos[d.id].x}, ${pos[d.id].y})`);

            cards.append('rect')
                .attr('width', cardW)
                .attr('height', cardH)
                .attr('rx', 8)
                .attr('fill', d => d.gender === 'F' ? '#3b2434' : '#1e2f44')
                .attr('stroke', d => d.gender === 'F' ? '#ec4899' : '#3b82f6')
                .attr('stroke-width', 2);

            cards.append('text')
                .attr('x', cardW / 2)
                .attr('y', 26)
                .attr('text-anchor', 'middle')
                .attr('fill', '#ffffff')
                .attr('font-family', 'sans-serif')
                .attr('font-size', '13px')
                .attr('font-weight', 'bold')
                .text(d => `${d.first_name} ${d.last_name || ''}`.trim());

            cards.append('text')
                .attr('x', cardW / 2)
                .attr('y', 46)
                .attr('text-anchor', 'middle')
                .attr('fill', '#cbd5e1')
                .attr('font-family', 'sans-serif')
                .attr('font-size', '11px')
                .text(d => {
                    if (!d.birth_year && !d.death_year) return '';
                    return `${d.birth_year || '?'} – ${d.death_year || ''}`;
                });
        });
}
