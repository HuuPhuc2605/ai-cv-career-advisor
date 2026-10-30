import assert from 'node:assert/strict';
import { test } from 'node:test';
import { cvProjectRepoKeys, repositoryKey } from './projectIdentity.ts';

test('a CV project URL identifies the same repository as GitHub evidence',()=>{
  const keys=cvProjectRepoKeys([
    {id:'profile-project-0',title:'Featured projects',content:'Service-Based E-Commerce System\nLink Github: https://github.com/Example/ECommerce',citations:['user:projects']},
    {id:'repo-project-8',title:'Featured projects',content:'different/repo\nGitHub: https://github.com/different/repo',citations:['github:fact']},
  ]);
  assert.deepEqual([...keys],['example/ecommerce']);
  assert.ok(keys.has(repositoryKey('example/ECommerce')!));
  assert.ok(keys.has(repositoryKey('Repo #8','https://github.com/Example/ECommerce/blob/sha/README.md')!));
  assert.ok(!keys.has(repositoryKey('different/repo')!));
});

test('a similarly named but different repository is not treated as a duplicate',()=>{
  const keys=cvProjectRepoKeys([{id:'profile-project-0',title:'Dự án nổi bật',
    content:'E-Commerce\nhttps://github.com/example/ecommerce',citations:['user:projects']}]);
  assert.ok(!keys.has(repositoryKey('example/ecommerce-v2')!));
});
