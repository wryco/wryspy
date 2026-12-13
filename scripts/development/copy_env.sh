#!/bin/bash

cp -n docker/development/backend/.env docker/development/backend/.env.local
cp -n docker/development/nginx/nginx.conf docker/development/nginx/nginx.conf.local
cp -n docker/development/nginx/wryspy-ssl.conf docker/development/nginx/wryspy-ssl.conf.local
