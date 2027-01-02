# Third-party licenses

## Globe map data: Natural Earth

Made with Natural Earth. Free vector and raster map data at https://www.naturalearthdata.com (public domain, no
permission or credit is required; this is a courtesy line and a thank you to its makers).
The land dots, borders, coastline and country outlines of the globe (`data_hm_vpn/globe.bin`) are made from the Natural Earth
1:50m and 1:110m files (countries, boundary lines, coastline) with the scripts in `tools/`.

## Online map (optional): OpenStreetMap

Nothing of OpenStreetMap is bundled. When you choose the OpenStreetMap map in Settings > Globe+Map, the app downloads map pieces (tiles)
from tile.openstreetmap.org and keeps a few of them on your disk (`data_hm_vpn/tilecache`, at most 300 files, for a week).
Map data © OpenStreetMap contributors, available under the Open Database License (ODbL): https://www.openstreetmap.org/copyright
The app follows the tile usage policy (https://operations.osmfoundation.org/policies/tiles/): its own User-Agent, at most 2 connections,
a local cache, and the credit link on the map. The dark look is made on your computer from the pieces as they came.

## Discord and Reddit outlines: Simple Icons

Source: https://simpleicons.org (CC0 1.0 Universal, public domain dedication, https://creativecommons.org/publicdomain/zero/1.0/).
Only the outline shapes are used (`data_hm_vpn/mark_shapes.py`), as small labels in the country list.
Discord and Reddit are trademarks of their respective owners. This app is not affiliated with or endorsed by them.

## Flag artwork: flag-icons 7.8.0

Source: https://github.com/lipis/flag-icons

```text
The MIT License (MIT)

Copyright (c) 2013 Panayiotis Lipiridis

Permission is hereby granted, free of charge, to any person obtaining a copy of
this software and associated documentation files (the "Software"), to deal in
the Software without restriction, including without limitation the rights to
use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies
of the Software, and to permit persons to whom the Software is furnished to do
so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
