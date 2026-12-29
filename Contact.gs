// Deploy under the BmXII Workspace account. Store CONTACT_RELAY_KEY in Script Properties.
function doPost(e) {
  function result(value) {
    return ContentService.createTextOutput(JSON.stringify(value))
      .setMimeType(ContentService.MimeType.JSON);
  }
  const denied = {accepted: false};
  if (!e || !e.postData || e.postData.length > 65536) return result(denied);
  const secret = PropertiesService.getScriptProperties().getProperty('CONTACT_RELAY_KEY');
  if (!secret || secret.length < 40) return result(denied);
  let data;
  try { data = JSON.parse(e.postData.contents); } catch (err) { return result(denied); }
  if (!data || data.key !== secret || !/^[0-9a-f]{10}$/.test(data.reference)) return result(denied);
  const f = data.fields;
  if (!f || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(f.email)) return result(denied);
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(2000)) return result(denied);
  try {
    const cache = CacheService.getScriptCache();
    const ack = {accepted: data.reference};
    if (cache.get(data.reference)) return result(ack);
    const count = Number(cache.get('hourly') || 0);
    if (count >= 30 || !MailApp.getRemainingDailyQuota()) return result(denied);
    const lines = ['name','email','phone','organization','service'].filter(k => f[k])
      .map(k => k[0].toUpperCase()+k.slice(1)+': '+f[k]);
    MailApp.sendEmail({
      to: 'admin@bmxii.online', replyTo: f.email,
      subject: 'New BmXII project inquiry ['+data.reference+']',
      body: ['BmXII website inquiry','',...lines,'','Message',f.message].join('\n')
    });
    cache.put(data.reference,'1',21600);
    cache.put('hourly',String(count+1),3600);
    return result(ack);
  } finally { lock.releaseLock(); }
}
