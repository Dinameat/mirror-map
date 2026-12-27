/* MirrorMap 0.2.0 • Dina Torabi • GPL-3.0-or-later
   The CLI and standalone report share a chart, ease rules and landmark fractions.
   Fit ranking is done before any display rounding. */
const MirrorEngine = (() => {
  const units = n => Math.round(n * 100);
  function compare(data, profile, garment, choice) {
    const sizes = garment.sizes.map((row, index) => {
      let total = 0, offset2 = 0;
      const checks = Object.entries(row.measurements).map(([landmark, garment_cm]) => {
        const [min_ease_cm, max_ease_cm] = garment.rules[landmark];
        const body_cm = profile[data.fields[landmark]];
        const [low, high] = [min_ease_cm, max_ease_cm].map(units);
        const ease = units(garment_cm) - units(body_cm);
        const change = Math.max(low, Math.min(high, ease)) - ease;
        const deviation = Math.abs(2 * ease - low - high);
        total += Math.abs(change);
        offset2 += deviation;
        return {landmark, body_cm, garment_cm, ease_cm: ease / 100, min_ease_cm, max_ease_cm,
                verdict: change > 0 ? 'tight' : change < 0 ? 'loose' : 'ok',
                violation_cm: Math.abs(change) / 100, offset_cm: deviation / 200,
                guide: data.guides[landmark], adjustment_cm: change / 100};
      });
      return {index, size: row.size, status: total ? 'no clean fit' : 'fits',
              total_violation_cm: total / 100, total_offset_cm: offset2 / 200, checks};
    });
    sizes.sort((a,b) => a.total_violation_cm - b.total_violation_cm ||
                       a.total_offset_cm - b.total_offset_cm || a.index - b.index);
    sizes.forEach((s,i) => {s.rank = i+1; delete s.index;});
    const selected = sizes.find(s => s.size === choice) || sizes[0];
    const {garment_id, garment_name, garment_type} = garment;
    return {garment_id, garment_name, garment_type, recommended_size: sizes[0].size,
            selected_size: selected.size, status: selected.status, sizes};
  }

  // Round rational numbers half away from zero, including exact pixel ties.
  function roundRatio(n, d, places) {
    const scale = 10n ** BigInt(places);
    const num = BigInt(Math.abs(n)) * scale, den = BigInt(d);
    const val = Number((num * 2n + den) / (den * 2n)) / Number(scale);
    return n < 0 && val ? -val : val;
  }
  function placement(data, person, frame) {
    const {height_cm, arm_cm, shoulder_cm, profile_id, profile_name} = person;
    const {width_px:w, height_px:h, head_top_y_px:head, floor_y_px:floor, center_x_px:cx} = frame;
    const span = floor - head, height = units(height_cm), den = 1000 * height;
    const points = [], frac = data.fractions;
    const shoulder = Math.round(frac.shoulder * 1000) * height;
    function point(name, fromFloor, dx = 0) {
      const x = cx * den + dx, y = floor * den - span * fromFloor;
      const clipped = [];
      if (x < 0) clipped.push('left');
      if (x > w * den) clipped.push('right');
      if (y < 0) clipped.push('top');
      if (y > h * den) clipped.push('bottom');
      points.push({point: name, kind: dx ? 'shoulder_end' : 'vertical',
                   x_px: roundRatio(x,den,1), y_px: roundRatio(y,den,1),
                   screen_y: roundRatio(den-fromFloor,den,4),
                   height_from_floor_cm: roundRatio(fromFloor,100000,1),
                   inside: !clipped.length, clipped});
    }
    for (const [name, fraction] of Object.entries(frac))
      point(name, Math.round(fraction * 1000) * height);
    point('wrist', shoulder - units(arm_cm) * 1000);
    const half = units(shoulder_cm) * span * 500;
    point('shoulder_left', shoulder, -half);
    point('shoulder_right', shoulder, half);
    return {profile: {profile_id, profile_name, height_cm: roundRatio(height,100,1),
                      shoulder_cm: roundRatio(units(shoulder_cm),100,1),
                      arm_cm: roundRatio(units(arm_cm),100,1)},
            frame: {...frame, body_span_px: span}, px_per_cm: roundRatio(span*100,height,2), points};
  }
  function report(data, profile, garments, frame, choices) {
    const place = placement(data, profile, frame);
    const items = garments.map(g => compare(data, profile, g, choices.get(g.garment_id)));
    return {version:data.version, profile, garments:items,
            all_selected_fit:items.every(item => item.status === 'fits'), placement:place,
            clipped_points:place.points.filter(p => !p.inside).map(p => p.point)};
  }
  return {compare, placement, report};
})();
if (typeof module !== 'undefined') module.exports = MirrorEngine;
