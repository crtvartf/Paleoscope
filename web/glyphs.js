// Lithic atlas glyphs and the reviewed Paleoscope designs.
export const defaultWreck='M3 9l18 6-5 3M3 9l1 5 3 2M11 11l3-9m-5 2 9 3M2 19q2-2 5 0t5 0 5 0 5 0'
const paths = {
  shipwreck:defaultWreck,
  anchor:'M12 7a2.5 2.5 0 1 1 0-5 2.5 2.5 0 1 1 0 5v15M6 10h12M3 14q1 6 9 8 8-2 9-8M2 18l1-4 4 2m10 0 4-2 1 4',
  mosaic:'M3 3h18v18H3zM3 12l9-9 9 9-9 9zM8 12l4-4 4 4-4 4z',
  alignment:'M2 16l1-4 4 1v4zM9 15l1-5h4l1 5zM17 13V8l4-1 1 5z',
  carbon:'M2 7l2-2v8M12 13V5l-5 6h7M22 10a6 6 0 1 0 0 9',
  remains:'M7 16a8 7 0 1 1 10 0v5H7zM10 19v2m4-2v2M7 11a1.5 1.5 0 1 0 3 0 1.5 1.5 0 1 0-3 0m7 0a1.5 1.5 0 1 0 3 0 1.5 1.5 0 1 0-3 0M12 14v1',
  ceramic:'M8 3h8l-1 4c0 2 5 2 5 7 0 3-3 6-4 7H8c-1-1-4-4-4-7 0-5 5-5 5-7zM5 11h14M5 16h14M7 13l2 1 3-1 3 1 2-1',
  jewel:'M3 4c0 15 18 15 18 0M9 18l3-4 3 4-3 4zM5 5h.2M19 5h.2M8 9h.2M16 9h.2',
  metal:'M2 7h14c0 2.6 2.2 3.8 6 3.8-1.8 1.6-4.4 2.2-7 2.2l-1.2 3H16V20H6v-4h2.2L7 13c-3.2-.4-5-2.6-5-6Z',
  stonetype:'M2 20l3-6h9l2 6zM6.5 17h.1M10 17.5h.1M15 3a4.5 4.5 0 1 0 0 9 4.5 4.5 0 1 0 0-9M18.2 10.2 22 14',
  midden:'M2 7L6 8 10 5 15 6 18 8 22 7 M2 11L6 12 11 10 16 10 22 11 M3 15Q12 23 21 15 M8 15h.5 M13 14h.5 M16 16h.5',
  pigment:'M12 2C10 6 5 11 5 15a7 7 0 0 0 14 0c0-4-5-9-7-13zM9 15q0 3 3 3',
  shaft:'M2 4H9V20H15V4H22 M5 8H9 M5 12H9 M5 16H9',

  tool:'M12 2 6 9 4 17l5 5 9-4 1-9-4-5zM12 2l2 9-5 11M6 9l8 2 4 7',
  house:'M3 11 12 4l9 7M5 10v10h14V10M10 20v-6h4v6',
  bead:'M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0M9 12a3 3 0 1 0 6 0 3 3 0 1 0-6 0',
  waterworks:'M3 5v14h18V5M3 11q3-4 6 0t6 0t6 0M3 15q3-4 6 0t6 0t6 0',
  track:'M9 9c-4 2-1 6-1 9 0 5 7 5 6 0-1-4 5-6 2-9-2-2-5-2-7 0ZM6 7v-.5M9 5V4m3 0V3m3 1V3m3 3V4',
  point:'M12 2 4 18l6-2v5h4v-5l6 2zM12 7v7',
  layers:'M2 7l10-4 10 4-10 4zM2 12l10 4 10-4M2 17l10 4 10-4',
  menhir: 'M5 20V9c0-3 1.5-5 3-5s2.5 2 2.5 5v11M13.5 20v-7c0-2 1.2-3.5 2.5-3.5s2.5 1.5 2.5 3.5v7M2 20h20',
  dolmen: 'M3 9.5l17-2.5 1 2.5-17 3zM6 12v8M17 10v10M2 20h20',
  circle: 'M19.5 10.6a1.4 1.4 0 1 1 0 2.8a1.4 1.4 0 1 1 0-2.8M17.3 15.9a1.4 1.4 0 1 1 0 2.8a1.4 1.4 0 1 1 0-2.8M12.0 18.1a1.4 1.4 0 1 1 0 2.8a1.4 1.4 0 1 1 0-2.8M6.7 15.9a1.4 1.4 0 1 1 0 2.8a1.4 1.4 0 1 1 0-2.8M4.5 10.6a1.4 1.4 0 1 1 0 2.8a1.4 1.4 0 1 1 0-2.8M6.7 5.3a1.4 1.4 0 1 1 0 2.8a1.4 1.4 0 1 1 0-2.8M12.0 3.1a1.4 1.4 0 1 1 0 2.8a1.4 1.4 0 1 1 0-2.8M17.3 5.3a1.4 1.4 0 1 1 0 2.8a1.4 1.4 0 1 1 0-2.8M12 10.8a1.2 1.2 0 1 1 0 2.4a1.2 1.2 0 1 1 0-2.4',
  column: 'M5.5 2H18.5 C23.1 2 23.2 9 18.9 9 C15.6 9 15.4 4.7 18.1 4.7 Q19.5 4.7 19.35 6.1 M5.5 2 C.9 2 .8 9 5.1 9 C8.4 9 8.6 4.7 5.9 4.7 Q4.5 4.7 4.65 6.1 M7.5 7H16.5 M9 7L8.3 19H15.7L15 7 M12 10V19 M5.7 21.5H18.3',
  tpillar: 'M9 6h6v3h-1.5v10h-3V9H9zM3 19c0-5 1.5-9 4-11.5M21 19c0-5-1.5-9-4-11.5M2 19h20',
  obelisk: 'M9 6l3-4 3 4 1 13H8zM9 6h6M12 6v13M6 22v-3h12v3z',
  pyramid: 'M12 3l10 17H2zM12 3l3 17',
  steppyr: 'M3 20h18M5 20v-4h14v4M7 16v-4h10v4M9 12V8h6v4M11 8V5h2v3',
  tower: 'M7 21V6h10v15M6 6h12M7 10.5h10M7 15h10M10 21v-3a2 2 0 0 1 4 0v3M4 21h16',
  facade: 'M2 21V8l3-4 4 1 3-2 4 2 3-1 3 4v13M6 13h12M7 13l5-3 5 3M7 13v8M17 13v8M10 21v-5h4v5',
  under: 'M2 4H7V7H10V10H13V13H16 M16 13V10A3 3 0 0 1 22 10V16H12V20H2V16Q2 12 6 12Q10 12 10 16H12 M6 16V20',
  cave: 'M2 20c1-8 5-14 10-14s9 6 10 14M8 20c0-4 1.8-7 4-7s4 3 4 7M2 20h20',
  tell: 'M2 19c3-6 6-9 10-9s7 3 10 9zM5 16h14M7.5 13h9',
  tumulus: 'M2 19c3-7 6-10 10-10s7 3 10 10M2 19h20M10 19v-3l2-1.5 2 1.5v3',
  submerged: 'M2 5c2-1.5 4-1.5 5 0s3 1.5 5 0 4-1.5 5 0 3 1.5 5 0M2 9c2-1.2 4-1.2 5 0s3 1.2 5 0 4-1.2 5 0 3 1.2 5 0M5 20v-6l2 1 2-1.5 2 1.5v5M14 20v-4h5v4M2 20h20',
  quarry: 'M2 20h20M2 20V8h6v4h6v4h8v4M15 6h6v5h-6z',
  masonry: 'M2 4H22V20H2Z M2 11L7 10.5 8 4 M7 10.5L6 15H11L12 11 17 10.5 16 4 M12 11L13 20 M17 10.5L22 11',
  ashlar: 'M2 5h20v15H2zM2 10h20M2 15h20M8 5v5M16 5v5M5 10v5M12 10v5M19 10v5M8 15v5M16 15v5',
  megablock: 'M2 9H22V20H2Z M13 9V20 M4 9V4H20V9 M9 4V9 M15 4V9',
  cyclopean: 'M2 19L3 13 9 11 12 15 11 20Z M12 15L16 10 21 12 22 19 11 20 M3 10L5 5 12 4 15 9 9 11Z M15 9L17 4 21 6 21 10Z',
  fieldstone: 'M2 4H22 M3 10Q2 7 5 7H8Q10 7 10 10Z M13 10Q13 6 18 7Q21 7 21 10Z M2 13H22 M4 17Q5 15 7 16L9 19H4Z M12 19Q11 16 15 16Q20 15 21 19Z',
  mudbrick: 'M3 20h8v-4.5H3zM13 20h8v-4.5h-8zM8 15.5h8V11H8z',
  reuse: 'M2 12H22V20H2Z M8 12V20 M16 12V20 M7 9L5 6 8 3 M5 6H16',
  layered: 'M2 3h20v18H2zM2 8h20M2 13.5h20M4.5 5.5h2.5M9.5 5.5h2M14.5 5.5h2.5M19 5.5h1M8 8v5.5M15 8v5.5M8.5 13.5L7 21M8.5 13.5l2.5 4 5-1 1-3M11 17.5l-1 3.5M16 16.5l3 4.5',
  chisel: 'M3 9L6 5 M9 9L12 5 M15 9L18 5 M6 18L9 14 M12 18L15 14 M18 18L21 14',
  sawcut: 'M2 5H22V19H2V16L17 11V8.6L2 13.6Z',
  arcsaw: 'M2 7H4A10 10 0 0 0 20 7H22V19H2Z',
  core: 'M7 5.5a5 2 0 1 0 10 0a5 2 0 1 0-10 0M7 5.5V18a5 2 0 0 0 10 0V5.5M7 10.5c3 1.5 7 1.5 10 0M7 14.5c3 1.5 7 1.5 10 0',
  hole: 'M2 4H22V20H2Z M7 12A5 5 0 1 0 17 12A5 5 0 1 0 7 12Z',
  pound: 'M2 6h4v12h12V6h4M6 8.5a2 2 0 0 1 0 4.5M6 13a2 2 0 0 1 0 4.5M18 8.5a2 2 0 0 0 0 4.5M18 13a2 2 0 0 0 0 4.5M7 18a2.5 2 0 0 1 5 0M12 18a2.5 2 0 0 1 5 0',
  boss: 'M5 6l12-1.5 2.5 6-1.5 8.5H6.5L4 12zM4.6 9.5H2.5v3h1.9M19.3 11.5h2.2v3h-1.9',
  relief: 'M3 4h18v16H3zM7 15c0-2.5 2-4 5-4h3l2-2 1.5 1-1 2.5c0 1.5-1 2.5-2.5 2.5H7zM8.5 15v2.5M15 15v2.5',
  petro: 'M2 20c0-7 4.5-14 10-14s10 7 10 14zM12 14a1 1 0 0 1 1 1 2 2 0 0 1-2 2 3 3 0 0 1-3-3 4 4 0 0 1 4-4',
  painting: 'M8 20v-7M8 13V7a1.5 1.5 0 0 1 3 0v5M11 12V5a1.5 1.5 0 0 1 3 0v7M14 12V7a1.5 1.5 0 0 1 3 0v6c0 4-2.5 7-6 7H9c-2 0-4-2-5-4l-1-3a1.5 1.5 0 0 1 2.5-1.3L8 15',
  statue: 'M12 3a2 2 0 1 1 0 4a2 2 0 1 1 0-4M9 8h6l1 7h-2v4h-4v-4H8zM6 19h12v2H6z',
  sky: 'M4 21v-8h3v8M17 21v-8h3v8M2 21h20M6 5l4 2.5 4-3 4 2M10 7.5l2 3M6 4.1a0.9 0.9 0 1 1 0 1.8a0.9 0.9 0 1 1 0-1.8M10 6.6a0.9 0.9 0 1 1 0 1.8a0.9 0.9 0 1 1 0-1.8M14 3.6a0.9 0.9 0 1 1 0 1.8a0.9 0.9 0 1 1 0-1.8M18 5.6a0.9 0.9 0 1 1 0 1.8a0.9 0.9 0 1 1 0-1.8M12 9.6a0.9 0.9 0 1 1 0 1.8a0.9 0.9 0 1 1 0-1.8',
  trapdoor: 'M3 3h18v18H3zM8.5 21l1.8-14h3.4l1.8 14',
  outcrop: 'M2 20c0-6 3-12 9-13s11 5 11 13zM6 20v-3h3v-3h3v-3h4',
  channel: 'M3 3v9h8v9M8 3v4h8v14' };
export const names = {
  anchor:'Anchor',mosaic:'Mosaic',alignment:'Stone alignment',
  carbon:'Radiocarbon',
  remains:'Human remains',ceramic:'Ceramics',jewel:'Jewelry',metal:'Metal',stonetype:'Stone type',midden:'Midden & human waste',
  pigment:'Notable chemicals',shaft:'Underground shaft',

  tool:'Stone tool',house:'Dwelling',bead:'Bead',waterworks:'Reservoir or dam',
  track:'Footprints',point:'Projectile point',layers:'Sediment layers',
  menhir: 'Standing stones',
  dolmen: 'Dolmen',
  circle: 'Stone circle',
  tpillar: 'T-pillar enclosure',
  column: 'Columns',
  obelisk: 'Obelisk',
  pyramid: 'Pyramid',
  steppyr: 'Step pyramid',
  tower: 'Tower',
  facade: 'Rock-cut façade',
  under: 'Underground city',
  cave: 'Cave',
  tell: 'Tell',
  tumulus: 'Burial mound',
  shipwreck:'Shipwreck',
  submerged: 'Submerged site',
  quarry: 'Quarry',
  masonry: 'Polygonal masonry',
  ashlar: 'Coursed ashlar',
  megablock: 'Megalithic block',
  cyclopean: 'Cyclopean',
  fieldstone: 'Fieldstone and mortar',
  mudbrick: 'Mudbrick',
  reuse: 'Reused course',
  layered: 'Layered masonry',
  chisel: 'Chisel strokes',
  sawcut: 'Straight saw cut',
  arcsaw: 'Circular cuts',
  core: 'Drill core',
  hole: 'Tube drill hole',
  pound: 'Scoop marks',
  boss: 'Knobs',
  relief: 'Relief carving',
  petro: 'Petroglyph',
  painting: 'Cave painting',
  statue: 'Statue',
  sky: 'Sky alignment',
  trapdoor: 'Trapezoidal doorway',
  outcrop: 'Carved outcrop',
  channel: 'Water channel' };
const groups = [
  ['Architecture','form','menhir dolmen circle tpillar column obelisk pyramid steppyr tower facade under cave tell tumulus quarry alignment house shaft trapdoor'],
  ['Masonry & construction','stone','masonry ashlar megablock cyclopean fieldstone mudbrick reuse layered'],
  ['Tool marks','marks','chisel sawcut arcsaw core hole pound boss'],
  ['Art & symbolism','art','relief petro painting mosaic statue sky outcrop'],
  ['Objects & materials','objects','tool bead point ceramic jewel metal stonetype pigment carbon'],
  ['Human activity','human','track layers remains midden'],
  ['Water & landscape','water','submerged shipwreck anchor channel waterworks']
].map(([title,tone,list])=>[title,tone,list.split(' ')])
const tones=new Map(groups.flatMap(([,tone,keys])=>keys.map(key=>[key,tone])))
const definitions={
  anchor:'Anchors used to moor vessels',mosaic:'A surface patterned with small pieces of stone, glass or tile',
  alignment:'A line of stones or boulders',
  obelisk:'Stone shafts described as obelisks, including unfinished, relocated and lost examples',
  menhir:'Upright stones placed in the landscape',dolmen:'A capstone on upright supports',circle:'Stones arranged in a ring',
  column:'Architectural supports, including bases and column drums',
  tpillar:'Enclosures with T-shaped stone pillars',pyramid:'Sloping faces rising to an apex',steppyr:'A pyramid built in tiers',
  tower:'A tall, narrow structure',facade:'A façade cut into bedrock',under:'Connected subterranean spaces',
  cave:'A natural rock cavity',tell:'A mound of accumulated occupation debris',tumulus:'An artificial rise of earth or stone',
  quarry:'Evidence of stone extraction',house:'Structural traces of habitation',shaft:'A vertical passage below ground',
  trapdoor:'An opening with sloping sides',masonry:'Fitted blocks with irregular faces',ashlar:'Dressed blocks laid in rows',
  megablock:'Unusually large building stones',cyclopean:'Walls of massive irregular blocks',fieldstone:'Natural stones joined by mortar',
  mudbrick:'Blocks formed from earth',reuse:'Older stonework used again',layered:'Distinct building courses or techniques',
  chisel:'Repeated narrow cutting marks',sawcut:'Linear grooves or kerfs',arcsaw:'Arc-shaped cuts deepest at the center',core:'Cylindrical cores or drill traces',
  hole:'Holes bored into a surface',pound:'Rounded depressions or scoops',boss:'Projections left on a stone face',
  relief:'Figures raised above a background',petro:'Images incised into rock',painting:'Colour applied to a surface',statue:'A three-dimensional figure',
  sky:'A proposed celestial orientation',outcrop:'Worked rock still in place',tool:'A shaped stone implement',bead:'A small perforated ornament',
  point:'A shaped tip for a projectile',ceramic:'Fired clay or pottery fragments',jewel:'Personal adornments',metal:'Metal objects or working debris, other than jewelry',stonetype:'Identified kinds of stone used at the site',pigment:'Identified substances, pigments or residues',
  track:'Impressions of feet in a surface',layers:'Distinct deposits of sediment',remains:'Human bone, teeth or tissue',midden:'Refuse heaps or deposits of human waste',
  shipwreck:'Remains of a wrecked vessel',submerged:'Remains now below water',channel:'A constructed passage for water',waterworks:'Structures for storing water',
  carbon:'Organic samples with laboratory dates'
}
names.tumulus='Mound'
names.statue='Sculpture or figurine'
names.painting='Painting or stencil'
names.petro='Rock engraving'
// Only keys this list draws: a key from data that it does not know is never shown or written into markup.
export function tags(site){
  return [...new Set(site.evidence.flatMap(e=>e.keys))].filter(k=>Object.hasOwn(names,k))
}
const heavierStrokes=new Set(['column','shaft','masonry','megablock','reuse','chisel','arcsaw'])
export function setWreck(path){
  paths.shipwreck=path
  for(const node of document.querySelectorAll('.symbol.shipwreck path'))node.setAttribute('d',path)
}
export function glyph(key){
  const tone=tones.get(key)
  const paint=key==='sawcut'||key==='hole'
    ? 'fill="currentColor" fill-rule="evenodd" stroke="none"'
    : 'fill="none" stroke="currentColor" stroke-width="'+(heavierStrokes.has(key)?1.65:1.55)+'" stroke-linecap="round" stroke-linejoin="round"'
  return '<svg class="symbol '+tone+(key==='shipwreck'?' shipwreck':'')+'" viewBox="0 0 24 24" '+paint+' aria-hidden="true"><path d="'+paths[key]+'"/></svg>'
}
// Customizable selects (appearance:base-select) draw the glyph; other browsers show the label alone.
export function glyphOption(key){
  const option=new Option(names[key],key)
  option.innerHTML=glyph(key)+'<span>'+names[key]+'</span>'
  return option
}
export function buildKey(){
  const list=document.querySelector('#glyphList')
  for(const [heading,tone,keys] of groups){
    list.insertAdjacentHTML('beforeend','<section><h3 class="'+tone+'">'+heading+'</h3><div class="keyGrid">'+keys.map(k=>
      '<button data-glyph="'+k+'" aria-pressed="false">'+glyph(k)+'<span>'+names[k]+'<em>'+definitions[k]+'</em></span><small title="Sites in the full atlas"></small></button>'
    ).join('')+'</div></section>')
  }
}

// The short description beside a site's name: its form, else its first find. 'Research lead' is the catalogue
// placeholder for a site with no recorded find, not a find, so it is never shown.
export function kind(s){
  const first=(s.finds||'').split(', ')[0]
  return s.form||(first==='Research lead'?'':first)
}
