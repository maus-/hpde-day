function matches(e, f, today) {
  if (e.cancelled || e.end_date < today) return false;
  if (f.region !== 'all' && e.region.toLowerCase() !== f.region) return false;
  if (f.organizers?.length && !f.organizers.some(name => name.toLowerCase() === (e.organizer_filter || e.organizer).toLowerCase())) return false;
  const track = `${e.track_canonical} ${e.track_config || ''} ${e.layout_id || ''}`.toLowerCase();
  if (f.tracks.length && !f.tracks.some(t => track.includes(t.toLowerCase()))) return false;
  if (f.novice_only && (e.instruction_available !== true || e.novice_friendly === false)) return false;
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
