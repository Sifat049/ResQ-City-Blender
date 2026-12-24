// The places you can go to. x = east, y = north, metres from the middle of the map (as in the Blender file).
// fly: [camera, looks at] with heights.  walk: [where you stand, looks at].  pin: where the place is on the map.
export const PLACES = [
  { id: 'notun-bazar', name: 'Notun Bazar', bn: 'নতুন বাজার', pin: [-1597, -165], fly: [[-1735, -300, 92], [-1572, -150, 6]], walk: [[-1652, -206], [-1600, -194, 6]] },
  { id: 'police', name: 'Vatara Police Station', bn: 'ভাটারা থানা', pin: [-1570, -195], fly: [[-1545, -128, 22], [-1571, -186, 4]], walk: [[-1564.2, -156.7], [-1571, -182, 5]] },
  { id: 'fire', name: 'Fire Station', bn: 'ফায়ার স্টেশন', pin: [-1559, -125], fly: [[-1590, -186, 24], [-1558, -128, 5]], walk: [[-1582.5, -144.6], [-1560, -130, 6]] },
  { id: 'madani', name: 'Madani Hospital', bn: 'মাদানী হসপিটাল', pin: [-1345, -42], fly: [[-1339, -128, 46], [-1346, -50, 12]], walk: [[-1345, -81], [-1345.5, -58, 10]] },
  { id: 'avenue', name: 'Madani Avenue', bn: 'মাদানী এভিনিউ', pin: [-700, -55], fly: [[-990, -120, 45], [-800, -50, 4]], walk: [[-975.5, -88.2], [-868, -69, 6]] },
  { id: 'umch', name: 'United Medical College Hospital', bn: 'ইউনাইটেড মেডিকেল কলেজ হাসপাতাল', pin: [745, -122], fly: [[790, -262, 46], [747, -125, 14]], walk: [[773, -187], [750, -140, 14]] },
  { id: 'masjid', name: 'Masjid Al Mustafa', bn: 'মসজিদ আল মুস্তফা', pin: [893, 45], fly: [[840, -80, 40], [893, 40, 18]], walk: [[871, -44], [893, 30, 17]] },
  { id: 'uiu', name: 'UIU', bn: 'ইউআইইউ', pin: [1060, -152], fly: [[902, -238, 52], [1040, -148, 20]], walk: [[965, -165], [1030, -150, 18]] },
  { id: 'unimart', name: 'Unimart', bn: 'ইউনিমার্ট', pin: [954, -230], fly: [[930, -165, 26], [955, -228, 4]], walk: [[946, -195], [953.5, -223, 3.6]] },
];
