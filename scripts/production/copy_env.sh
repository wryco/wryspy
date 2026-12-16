#!/bin/bash

cp docker/production/backend/.env docker/production/backend/.env.local
cp docker/production/mysql/.env docker/production/mysql/.env.local
cp docker/production/nginx/nginx.conf docker/production/nginx/nginx.conf.local
cp docker/production/nginx/wryspy-ssl.conf docker/production/nginx/wryspy-ssl.conf.local
