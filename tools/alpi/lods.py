"""Job lists for simplify.py: triangle budgets of trunks, branches and rocks.   py -3.12 tools/alpi/lods.py FOLDER"""
import json,sys
J=[]
A=[]
for s in 'abc':
    A.append(dict(model='fir_tree_01',node=f'fir_tree_01_{s}',**{'except':['twig']},targets=[3600,700],out=f'fir_{s}'))
json.dump(A,open(sys.argv[1]+'/j1.json','w'))
A=[dict(model='pine_tree_01',node=f'pine_tree_01_{s}',**{'except':['twig']},targets=[3600,700],out=f'pine_{s}') for s in 'abc']
json.dump(A,open(sys.argv[1]+'/j2.json','w'))
A=[dict(model='jacaranda_tree',materials=['trunk'],targets=[2600,600],out='jacaranda'),
   dict(model='jacaranda_tree',materials=['branches'],targets=[5000,900],out='jacaranda_b'),
   dict(model='island_tree_01',**{'except':['leaves','branches']},targets=[2600,600],out='island1'),
   dict(model='island_tree_01',materials=['branches'],targets=[4500,700],out='island1_b'),
   dict(model='island_tree_02',**{'except':['leaves','branches']},targets=[2400,600],out='island2'),
   dict(model='island_tree_02',materials=['branches'],targets=[4500,700],out='island2_b'),
   dict(model='tree_small_02',materials=['trunk'],targets=[2200,500],out='small2'),
   dict(model='tree_small_02',materials=['branches'],targets=[3500,700],out='small2_b')]
json.dump(A,open(sys.argv[1]+'/j3.json','w'))
A=[dict(model='searsia_lucida',node=f'searsia_lucida_{s}',**{'except':['leaves','twigs']},targets=[1500,300],out=f'lucida_{s}') for s in 'abcd']
A+=[dict(model='searsia_burchellii',node=f'burchellii_{s}',**{'except':['leaves','twigs']},targets=[1600,300],out=f'burch_{s}') for s in ('large','medium','small')]
A+=[dict(model='othonna_cerarioides',node=f'cerarioides_{s}',**{'except':['leaves']},targets=[900,200],out=f'othonna_{s}') for s in 'abd']
A+=[dict(model='wild_rooibos_bush',node=f'bush_{s}',**{'except':['leaves','twigs']},targets=[700,160],out=f'rooibos_{s}') for s in 'ab']
A+=[dict(model='fir_sapling',node=f'sapling_{s}',materials=['branches'],targets=[400,160],out=f'firling_{s}') for s in 'ab']
A+=[dict(model='pine_sapling_small',node=f'small_{s}',materials=['bark'],targets=[400,160],out=f'pineling_{s}') for s in 'ab']
A+=[dict(model='fern_02',node=f'fern_02_{s}',targets=[900,300],out=f'fern_{s}',weld=False) for s in 'bc']
json.dump(A,open(sys.argv[1]+'/j4.json','w'))
T=[4200,1100,260,64]
A=[dict(model='boulder_01',targets=T,out='boulder1'),dict(model='namaqualand_boulder_02',targets=T,out='boulder2'),dict(model='namaqualand_boulder_03',targets=T,out='boulder3')]
A+=[dict(model='rock_moss_set_01',node=f'rock0{k}',targets=[3000,900,220,60],out=f'moss{k}') for k in range(1,7)]
A+=[dict(model='rock_moss_set_02',node=f'rock{k:02}',targets=[2000,600,160,50],out=f'moss{k}') for k in range(7,14)]
A+=[dict(model='namaqualand_cliff_01',targets=[9000,2400,600,150],out='cliff1'),dict(model='namaqualand_cliff_02',targets=[12000,3200,800,200],out='cliff2'),
    dict(model='mountainside',targets=[12000,3200,800,200],out='mountainside'),dict(model='rock_face_01',targets=[5000,1400,350,90],out='face1'),dict(model='rock_face_02',targets=[5000,1400,350,90],out='face2'),
    dict(model='dead_tree_trunk_02',targets=[2600,700,160],out='log'),dict(model='tree_stump_01',targets=[1800,500,120],out='stump')]
json.dump(A,open(sys.argv[1]+'/j5.json','w'))
