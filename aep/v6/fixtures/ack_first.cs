async Task Publish() { await producer.SendConfirmed(); }
async Task Retry() { ids.Reuse(); scheduler.Retry(); }
async Task Consume() { await consumer.Ack(); await store.CommitEffectAndId(); }
async Task Configure() { dedup.Retention(10); scheduler.Delay(2); }
