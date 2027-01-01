import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readingPlan,spokenUz} from './webapp/narration.mjs'

// The same amount and suffix must have the same pronunciation and prosody,
// rather than being split into a decimal and another cardinal.
const grouped = [
  [
    "Нархи 12,345,678 сўм.",
    "Нархи 12345678 сўм."
  ],
  [
    "Нархи 12.345.678 сўм.",
    "Нархи 12345678 сўм."
  ],
  [
    "Нархи 12,345,678 доллар.",
    "Нархи 12345678 доллар."
  ],
  [
    "Нархи 12.345.678 евро.",
    "Нархи 12345678 евро."
  ],
  [
    "НАРХИ 12,345,678 СЎМ.",
    "НАРХИ 12345678 СЎМ."
  ],
  [
    "Нархи 12,345,678 Сўм.",
    "Нархи 12345678 Сўм."
  ],
  [
    "Нархи −12,345,678 сўм.",
    "Нархи −12345678 сўм."
  ]
]
const unchanged = [
  [
    "Narxi 12,345,678 so‘m.",
    "narxi oʻn ikki million uch yuz qirq besh ming olti yuz yetmish sakkiz soʻm."
  ],
  [
    "Narxi 12.345.678 so‘m.",
    "narxi oʻn ikki million uch yuz qirq besh ming olti yuz yetmish sakkiz soʻm."
  ],
  [
    "Нархи 4.5 сўм.",
    "narxi toʻrt butun oʻndan besh soʻm."
  ],
  [
    "Нархи 12,345 сўм.",
    "narxi oʻn ikki butun mingdan uch yuz qirq besh soʻm."
  ],
  [
    "Нархи 12,345.678 сўм.",
    "narxi oʻn ikki butun mingdan uch yuz qirq besh,olti yuz yetmish sakkiz soʻm."
  ],
  [
    "Нархи 12.123.45.67 сўм.",
    "narxi oʻn ikki.yuz yigirma uch.qirq besh.oltmish yetti soʻm."
  ],
  [
    "Нархи 192.168.123.100 сўм.",
    "narxi yuz toʻqson ikki.yuz oltmish sakkiz.yuz yigirma uch.yuz soʻm."
  ],
  [
    "Нархи 123.456.789.123 сўм.",
    "narxi yuz yigirma uch.toʻrt yuz ellik olti.yetti yuz sakson toʻqqiz.yuz yigirma uch soʻm."
  ],
  [
    "Нархи 12,345,678 сўмлик.",
    "narxi oʻn ikki butun mingdan uch yuz qirq besh,olti yuz yetmish sakkiz soʻmlik."
  ],
  [
    "Нархи 12 345 678 сўм.",
    "narxi oʻn ikki million uch yuz qirq besh ming olti yuz yetmish sakkiz soʻm."
  ],
  [
    "Soat 14:05 da.",
    "soat oʻn toʻrt, nol beshda."
  ],
  [
    "ID12,345,678 сўм.",
    "id12,uch yuz qirq besh butun mingdan olti yuz yetmish sakkiz soʻm."
  ],
  [
    "Narxi 12,345,678 SO‘M.",
    "narxi oʻn ikki butun mingdan uch yuz qirq besh,olti yuz yetmish sakkiz soʻm."
  ]
]
test('Cyrillic repeated currency grouping matches ungrouped reading in all four styles',()=>{
  for(const [input,reference] of grouped){
    for(const style of ['natural','calm','story','news']){
      assert.deepEqual(readingPlan(input,style),readingPlan(reference,style),input+' / '+style)
    }
  }
})
test('keep exact legacy controls outside the Cyrillic currency rule',()=>{
  for(const [input,reference] of unchanged)assert.equal(readingPlan(input).map(p=>p.text).join(' '),reference,input)
})
test('currency dictionary still works with grouped Cyrillic input',()=>{
  const dictionary='сўм=валюта'
  assert.deepEqual(readingPlan('Нархи 12,345,678 сўм.','natural',dictionary),
    readingPlan('Нархи 12345678 сўм.','natural',dictionary))
  assert.equal(spokenUz('Нархи 12,345,678 сўм.',dictionary),'narxi oʻn ikki million uch yuz qirq besh ming olti yuz yetmish sakkiz valyuta.')
})
