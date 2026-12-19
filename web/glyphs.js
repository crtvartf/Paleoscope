// Paths and groupings from the supplied Lithic atlas.
const paths = {
  carbon:'M2 7l2-2v8M12 13V5l-5 6h7M22 10a6 6 0 1 0 0 9',
  remains:'M7 16a8 7 0 1 1 10 0v5H7zM10 19v2m4-2v2M7 11a1.5 1.5 0 1 0 3 0 1.5 1.5 0 1 0-3 0m7 0a1.5 1.5 0 1 0 3 0 1.5 1.5 0 1 0-3 0M12 14v1',
  ceramic:'M8 3h8l-1 4c0 2 5 2 5 7 0 3-3 6-4 7H8c-1-1-4-4-4-7 0-5 5-5 5-7zM5 11h14M5 16h14M7 13l2 1 3-1 3 1 2-1',
  jewel:'M3 4c0 15 18 15 18 0M9 18l3-4 3 4-3 4zM5 5h.2M19 5h.2M8 9h.2M16 9h.2',
  waste:'M4 5h16M6 5l2 15h8l2-15M10 10q2-3 4 0t-2 5l-2-1z',
  midden:'M2 19h20M3 16l4-6 3 1 3-6 4 5 2 1 2 5zM11 14l2-1m3 1h1M13 9h.5',
  pigment:'M12 2C10 6 5 11 5 15a7 7 0 0 0 14 0c0-4-5-9-7-13zM9 15q0 3 3 3',
  shaft:'M2 4h6v16h8V4h6M8 8h8M8 12h8M8 16h8',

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
  tpillar: 'M9 6h6v3h-1.5v10h-3V9H9zM3 19c0-5 1.5-9 4-11.5M21 19c0-5-1.5-9-4-11.5M2 19h20',
  pyramid: 'M12 3l10 17H2zM12 3l3 17',
  steppyr: 'M3 20h18M5 20v-4h14v4M7 16v-4h10v4M9 12V8h6v4M11 8V5h2v3',
  tower: 'M7 21V6h10v15M6 6h12M7 10.5h10M7 15h10M10 21v-3a2 2 0 0 1 4 0v3M4 21h16',
  facade: 'M2 21V8l3-4 4 1 3-2 4 2 3-1 3 4v13M6 13h12M7 13l5-3 5 3M7 13v8M17 13v8M10 21v-5h4v5',
  under: 'M2 5h20M11 5v4M5 9h12v4H5zM9 13v3M7 16h12v4H7z',
  cave: 'M2 20c1-8 5-14 10-14s9 6 10 14M8 20c0-4 1.8-7 4-7s4 3 4 7M2 20h20',
  tell: 'M2 19c3-6 6-9 10-9s7 3 10 9zM5 16h14M7.5 13h9',
  tumulus: 'M2 19c3-7 6-10 10-10s7 3 10 10M2 19h20M10 19v-3l2-1.5 2 1.5v3',
  submerged: 'M2 5c2-1.5 4-1.5 5 0s3 1.5 5 0 4-1.5 5 0 3 1.5 5 0M2 9c2-1.2 4-1.2 5 0s3 1.2 5 0 4-1.2 5 0 3 1.2 5 0M5 20v-6l2 1 2-1.5 2 1.5v5M14 20v-4h5v4M2 20h20',
  quarry: 'M2 20h20M2 20V8h6v4h6v4h8v4M15 6h6v5h-6z',
  masonry: 'M4 4h16v16H4zM8 8l4-1.5 4 1.5 1 4-1.5 3-4.5 1-3-1.5-.5-3.5zM8 8L6.5 4M12 6.5V4M16 8l4-1M17 12l3 .5M15.5 15l1.5 5M11 16l-1 4M8 14.5L4 16M7.5 11L4 10',
  ashlar: 'M2 5h20v15H2zM2 10h20M2 15h20M8 5v5M16 5v5M5 10v5M12 10v5M19 10v5M8 15v5M16 15v5',
  megablock: 'M2 6h20v4H2zM7 6v4M12 6v4M17 6v4M2 10h20v10H2zM12 10v10',
  cyclopean: 'M2 20h20M3 20c-.5-3 1-5.5 4-5.5s4.5 2.5 4 5.5M11 20c0-3.5 2-6 5-6s5 2.5 5 6M5 14.5c-1-3.5 1-7 4.5-7s5 3 4 6.5M13.5 13.5c0-3.5 2-6 4.5-6s4 3 3.5 6.5',
  fieldstone: 'M2 5h20v15H2zM5 8l5-.5.5 4-5 .5zM13 8.5l5-.5v4l-5 .5zM5.5 14.5l4.5.5-.5 3-4-.5zM13.5 15l5-.5.5 3h-5z',
  mudbrick: 'M3 20h8v-4.5H3zM13 20h8v-4.5h-8zM8 15.5h8V11H8z',
  reuse: 'M3 13h18v8H3zM10 13v8M3 5h18v8M3 9h18M7 5v4M12 5v4M17 5v4M5 9v4M9.5 9v4M14 9v4M18.5 9v4',
  layered: 'M2 3h20v18H2zM2 8h20M2 13.5h20M4.5 5.5h2.5M9.5 5.5h2M14.5 5.5h2.5M19 5.5h1M8 8v5.5M15 8v5.5M8.5 13.5L7 21M8.5 13.5l2.5 4 5-1 1-3M11 17.5l-1 3.5M16 16.5l3 4.5',
  chisel: 'M3 5h18v14H3zM6.5 8l2 8M10.5 8l2 8M14.5 8l2 8',
  sawcut: 'M3 5h18v15H3zM10 5v9h2V5M14 8h5M14 10.5h5M14 13h5',
  arcsaw: 'M3 5h18v15H3zM5 20a11 11 0 0 1 11-11M8.5 20a7.5 7.5 0 0 1 7.5-7.5M12 20a4 4 0 0 1 4-4',
  core: 'M7 5.5a5 2 0 1 0 10 0a5 2 0 1 0-10 0M7 5.5V18a5 2 0 0 0 10 0V5.5M7 10.5c3 1.5 7 1.5 10 0M7 14.5c3 1.5 7 1.5 10 0',
  hole: 'M3 5h18v15H3zM12 8a4.5 4.5 0 1 1 0 9a4.5 4.5 0 1 1 0-9M12 10.5a2 2 0 1 1 0 4a2 2 0 1 1 0-4',
  wedge: 'M3 7h18v13H3zM5 7v3h2V7M9.5 7v3h2V7M14 7v3h2V7M18.5 7v3h2V7M3 14h3M8 14h3M13 14h3M18 14h3',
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
  carbon:'Radiocarbon',
  remains:'Human remains',ceramic:'Ceramics',jewel:'Jewelry',midden:'Midden (refuse heap)',waste:'Human waste deposit',
  pigment:'Notable chemicals',shaft:'Underground shaft',

  tool:'Stone tool',house:'Dwelling',bead:'Bead',waterworks:'Reservoir or dam',
  track:'Footprints',point:'Projectile point',layers:'Sediment layers',
  menhir: 'Standing stones',
  dolmen: 'Dolmen',
  circle: 'Stone circle',
  tpillar: 'T-pillar enclosure',
  pyramid: 'Pyramid',
  steppyr: 'Step pyramid',
  tower: 'Tower',
  facade: 'Rock-cut façade',
  under: 'Underground city',
  cave: 'Cave',
  tell: 'Tell',
  tumulus: 'Burial mound',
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
  arcsaw: 'Arc-shaped saw marks',
  core: 'Drill core',
  hole: 'Tube drill hole',
  wedge: 'Wedge slots',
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
  ['Architecture','form','menhir dolmen circle tpillar pyramid steppyr tower facade under cave tell tumulus quarry house shaft trapdoor'],
  ['Masonry & construction','stone','masonry ashlar megablock cyclopean fieldstone mudbrick reuse layered'],
  ['Tool marks','marks','chisel sawcut arcsaw core hole wedge pound boss'],
  ['Art & symbolism','art','relief petro painting statue sky outcrop'],
  ['Objects & materials','objects','tool bead point ceramic jewel pigment carbon'],
  ['Human activity','human','track layers remains midden waste'],
  ['Water & landscape','water','submerged channel waterworks']
].map(([title,tone,list])=>[title,tone,list.split(' ')])
const tones=new Map(groups.flatMap(([,tone,keys])=>keys.map(key=>[key,tone])))
const definitions={
  menhir:'Upright stones placed in the landscape',dolmen:'A capstone on upright supports',circle:'Stones arranged in a ring',
  tpillar:'Enclosures with T-shaped stone pillars',pyramid:'Sloping faces rising to an apex',steppyr:'A pyramid built in tiers',
  tower:'A tall, narrow structure',facade:'A façade cut into bedrock',under:'Connected subterranean spaces',
  cave:'A natural rock cavity',tell:'A mound of accumulated occupation debris',tumulus:'An artificial rise of earth or stone',
  quarry:'Evidence of stone extraction',house:'Structural traces of habitation',shaft:'A vertical passage below ground',
  trapdoor:'An opening with sloping sides',masonry:'Fitted blocks with irregular faces',ashlar:'Dressed blocks laid in rows',
  megablock:'Unusually large building stones',cyclopean:'Walls of massive irregular blocks',fieldstone:'Natural stones joined by mortar',
  mudbrick:'Blocks formed from earth',reuse:'Older stonework used again',layered:'Distinct building courses or techniques',
  chisel:'Repeated narrow cutting marks',sawcut:'Linear grooves or kerfs',arcsaw:'Curving grooves on stone',core:'Cylindrical cores or drill traces',
  hole:'Holes bored into a surface',wedge:'Slots associated with splitting stone',pound:'Rounded depressions or scoops',boss:'Projections left on a stone face',
  relief:'Figures raised above a background',petro:'Images incised into rock',painting:'Colour applied to a surface',statue:'A three-dimensional figure',
  sky:'A proposed celestial orientation',outcrop:'Worked rock still in place',tool:'A shaped stone implement',bead:'A small perforated ornament',
  point:'A shaped tip for a projectile',ceramic:'Fired clay or pottery fragments',jewel:'Personal adornments',pigment:'Identified substances, pigments or residues',
  track:'Impressions of feet in a surface',layers:'Distinct deposits of sediment',remains:'Human bone, teeth or tissue',midden:'Accumulated discarded material',
  waste:'Deposits of human excrement',submerged:'Remains now below water',channel:'A constructed passage for water',waterworks:'Structures for storing water',
  carbon:'Organic samples with laboratory dates'
}
names.tumulus='Mound'
names.statue='Sculpture or figurine'
names.painting='Painting or stencil'
names.petro='Rock engraving'
export function tags(site){
  return [...new Set(site.evidence.flatMap(e=>e.keys))]
}
export function glyph(key){
  const tone=tones.get(key)
  return '<svg class="symbol '+tone+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.55" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+paths[key]+'"/></svg>'
}
export function buildKey(){
  const list=document.querySelector('#glyphList')
  for(const [heading,tone,keys] of groups){
    list.insertAdjacentHTML('beforeend','<section><h3 class="'+tone+'">'+heading+'</h3><div class="keyGrid">'+keys.map(k=>
      '<button data-glyph="'+k+'" aria-pressed="false">'+glyph(k)+'<span>'+names[k]+'<em>'+definitions[k]+'</em></span><small title="Sites in the full atlas"></small></button>'
    ).join('')+'</div></section>')
  }
}
