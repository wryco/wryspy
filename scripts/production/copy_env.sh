#!/bin/bash

cp -n docker/production/backend/.env docker/production/backend/.env.local
cp -n docker/production/nginx/nginx.conf docker/production/nginx/nginx.conf.local
cp -n docker/production/nginx/wryspy-ssl.conf docker/production/nginx/wryspy-ssl.conf.local
