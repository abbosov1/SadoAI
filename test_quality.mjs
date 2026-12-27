import {test} from 'node:test'
import assert from 'node:assert/strict'
import {measure,writtenNumberReview} from './webapp/quality.mjs'

test('Uzbek letters are distinct across equivalent apostrophe shapes',()=>{
  assert.equal(measure("O‘zbek, G‘isht!", "o'zbek gʻisht").edits,0)
  assert.equal(measure('o‘t','ot').edits,1)
  assert.equal(measure('bog‘','bog').edits,1)
  assert.equal(measure('ma’no','mano').edits,1)
  assert.equal(measure('O‘t','o‘t',false).edits,1)
})
test('Loss, extra text, replacement and empty reference',()=>{
  assert.deepEqual(measure('a b c',''),{edits:3,total:3,substitutions:0,deletions:3,insertions:0})
  assert.equal(measure('a b c','a c').deletions,1)
  assert.equal(measure('a c','a b c').insertions,1)
  assert.equal(measure('a b c','a d c').substitutions,1)
  assert.throws(()=>measure('...','a b c'))
  assert.throws(()=>measure('a '.repeat(3000),'b '.repeat(3000)))
})

test('Written numeric differences remain visible without changing historical WER',()=>{
  for(const [gold,actual] of [['−4.5%','4.5'],['14:05','14 05'],['2%','2'],['2026-12-27','2026-12-28'],['8','sakkiz'],['1 2','2 1']]){
    assert.equal(writtenNumberReview(gold,actual).differ,true)
  }
  assert.equal(measure('−4.5%','4.5').edits,0)
  assert.equal(writtenNumberReview('− 4.5 %','-4.5%').differ,false)
  assert.equal(writtenNumberReview('Soat 14:05, jami 15 kg.','soat 14:05 jami 15 kg').differ,false)
  assert.equal(writtenNumberReview('Salom','Salom').differ,false)
})
