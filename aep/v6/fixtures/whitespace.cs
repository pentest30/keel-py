async Task Publish() { await producer.SendConfirmed();
   }
async Task Retry() { ids.Reuse();
   scheduler.Retry();
   }
async Task Consume() { await store.CommitEffectAndId();
   await consumer.Ack();
   }
async Task Configure() { dedup.Retention(10);
   scheduler.Delay(2);
   }
