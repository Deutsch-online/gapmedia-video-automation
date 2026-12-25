import { EventEmitter } from 'node:events';
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { postLongVideo } from '../lib/telegram.mjs';

test('one bounded multipart TLS request waits for the actual response', async () => {
  let calls = 0; const form = new FormData();
  form.append('chat_id', '123'); form.append('video', new Blob(['fixture'], {type:'video/mp4'}), 'test.mp4');
  const fake = (url, opts, callback) => {
    calls++; assert.equal(url,'https://api.telegram.org/test'); assert.equal(opts.method,'POST');
    assert.match(opts.headers['content-type'],/multipart\/form-data; boundary=/);
    assert.ok(opts.signal instanceof AbortSignal);
    const req=new EventEmitter(); req.end=body=>{
      assert.equal(body.length,opts.headers['content-length']); assert.ok(body.includes(Buffer.from('fixture')));
      const res=new EventEmitter(); res.statusCode=200; callback(res);
      res.emit('data',Buffer.from('{"ok":true,"result":{"message_id":1234}}')); res.emit('end');
    }; return req;
  };
  const result=await postLongVideo('https://api.telegram.org/test',form,720000,fake);
  assert.equal(calls,1); assert.equal(result.json.result.message_id,1234);
});
test('network failure is returned without a retry', async () => {
  let calls=0; const form=new FormData(); form.append('chat_id','fixture');
  const fake=()=>{calls++; const req=new EventEmitter(); req.end=()=>req.emit('error',new Error('timeout')); return req;};
  await assert.rejects(postLongVideo('https://api.telegram.org/test',form,720000,fake),/timeout/);
  assert.equal(calls,1);
});
