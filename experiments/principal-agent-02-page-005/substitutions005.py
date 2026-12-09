"""Additional exact substitutions encountered by the unchanged 0.005 shaper on page 005."""
from renderer.fatiha import SUBSTITUTIONS
SUBSTITUTIONS.update({
    'uni0654064F':[('\u0623\u064f',(0,1))],
    'uni0651064F':[('\u0651\u064f',(0,1))],
    'uni06440627.fina':[('\u0644\u0627',(0,1))],
    'uni0627.fina':[('\u0623',(0,)),('\u0625',(0,))],
})
SUBSTITUTIONS['uni06440627'].append(('\u0644\u0651\u064e\u0627',(0,3)))
