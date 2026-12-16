#!/bin/bash

cp docker/development/backend/.env docker/development/backend/.env.local
cp docker/development/mysql/.env docker/development/mysql/.env.local
cp docker/development/nginx/nginx.conf docker/development/nginx/nginx.conf.local
cp docker/development/nginx/wryspy-ssl.conf docker/development/nginx/wryspy-ssl.conf.local
