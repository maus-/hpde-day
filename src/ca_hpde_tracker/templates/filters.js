function hasRuleFilters(f) {
  return [f.point_by, f.passing_zones, f.requirement].some(value => value && value !== 'all');
}

function matchingGroups(e, f, today) {
  const groups = e.rules?.groups?.length ? e.rules.groups : [{name:'Rules unverified', point_by:'unknown', passing_zones:'unknown', requirements:[], applies_on:[]}];
  return groups.filter(g => {
    if (g.applies_on?.length && !g.applies_on.some(day => {
      if (today && day < today) return false;
      const weekend = [0,6].includes(new Date(day+'T12:00:00Z').getUTCDay());
      return f.days === 'all' || (f.days === 'weekend' ? weekend : !weekend);
    })) return false;
    return (f.point_by === 'all' || g.point_by === f.point_by)
      && (f.passing_zones === 'all' || g.passing_zones === f.passing_zones)
      && (f.requirement === 'all' || (f.requirement === 'unknown' && !g.requirements.length) || g.requirements.some(r => r.kind === f.requirement));
  });
}

function matches(e, f, today) {
  if (e.cancelled || e.end_date < today) return false;
  if (f.region !== 'all' && e.region.toLowerCase() !== f.region) return false;
  if (f.organizers?.length && !f.organizers.some(name => name.toLowerCase() === (e.organizer_filter || e.organizer).toLowerCase())) return false;
  const track = `${e.track_canonical} ${e.track_config || ''} ${e.layout_id || ''}`.toLowerCase();
  if (f.tracks.length && !f.tracks.some(t => track.includes(t.toLowerCase()))) return false;
  if (hasRuleFilters(f) && !matchingGroups(e, f, today).length) return false;
  if (f.porsche_only && !e.porsche_specific) return false;
  if (f.hide_strict_sound && e.sound_limit_db !== null && e.sound_limit_db <= 92) return false;
  if (f.days !== 'all') {
    let found = false;
    for (let d = new Date(e.start_date + 'T12:00:00Z'); d <= new Date(e.end_date + 'T12:00:00Z'); d.setUTCDate(d.getUTCDate() + 1)) {
      const weekend = [0,6].includes(d.getUTCDay());
      if (f.days === 'weekend' ? weekend : !weekend) found = true;
    }
    if (!found) return false;
  }
  return `${e.title} ${e.organizer} ${track}`.toLowerCase().includes(f.search.toLowerCase());
}
