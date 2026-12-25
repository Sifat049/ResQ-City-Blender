// The places you can go to. x = east, y = north, metres from the middle of the map (as in the Blender file).
// fly: [camera, looks at] with heights.  walk: [where you stand, looks at].  pin: where the place is on the map.  inside: a building with rooms.
export const PLACES = [
  { id: 'notun-bazar', name: 'Notun Bazar', bn: 'নতুন বাজার', pin: [-1597, -165], fly: [[-1735, -300, 92], [-1572, -150, 6]], walk: [[-1590.5, -146.8], [-1556, -166, 5]] },
  { id: 'police', name: 'Vatara Police Station', bn: 'ভাটারা থানা', pin: [-1570, -195], fly: [[-1545, -128, 22], [-1571, -186, 4]], walk: [[-1564.2, -156.7], [-1571, -182, 5]], inside: 'vatara_police' },
  { id: 'fire', name: 'Fire Station', bn: 'ফায়ার স্টেশন', pin: [-1559, -125], fly: [[-1590, -186, 24], [-1558, -128, 5]], walk: [[-1582.5, -144.6], [-1560, -130, 6]], inside: 'baridhara_fire' },
  { id: 'madani', name: 'Madani Hospital', bn: 'মাদানী হসপিটাল', pin: [-1345, -42], fly: [[-1339, -128, 46], [-1346, -50, 12]], walk: [[-1350.5, -69], [-1344.5, -58, 3.2]], inside: 'madani_hospital' },
  { id: 'avenue', name: 'Madani Avenue', bn: 'মাদানী এভিনিউ', pin: [-700, -55], fly: [[-990, -120, 45], [-800, -50, 4]], walk: [[-975.5, -88.2], [-868, -69, 6]] },
  { id: 'umch', name: 'United Medical College Hospital', bn: 'ইউনাইটেড মেডিকেল কলেজ হাসপাতাল', pin: [745, -122], fly: [[790, -262, 46], [747, -125, 14]], walk: [[773, -187], [750, -140, 14]] },
  { id: 'masjid', name: 'Masjid Al Mustafa', bn: 'মসজিদ আল মুস্তফা', pin: [893, 45], fly: [[985, -4, 36], [897, 44, 17]], walk: [[942.4, 34.6], [905, 38.6, 10]], inside: 'masjid' },
  { id: 'uiu', name: 'UIU', bn: 'ইউআইইউ', pin: [1072, -152], fly: [[1010, -296, 50], [1064, -170, 17]], walk: [[1043, -227.5], [1064, -180, 11]], inside: 'uiu' },
  { id: 'uiu-field', name: 'UIU playing field', bn: 'ইউআইইউ মাঠ', pin: [1024, 22], fly: [[985, 40, 38], [1056, -125, 18]], walk: [[1031, -14], [1054, -110, 21]] },
  { id: 'unimart', name: 'Unimart', bn: 'ইউনিমার্ট', pin: [966, -205], fly: [[952, -140, 20], [967, -185, 3]], walk: [[958, -166], [966.5, -181, 4.2]], inside: 'unimart' },
];
