import unittest
from datetime import date
from unittest.mock import patch
from bs4 import BeautifulSoup
from update_menu import hall_meal, garden_days, garden_meal
class MenuTests(unittest.TestCase):
 def test_both_meals_and_date(self):
  html='<div class="wysiwyg">December 11, 2026<br>Breakfast<br>Eggs<br>Lunch<br>11:30 a.m. - 2:30 p.m.<br>Pizza<br>Salad Bar<br>Grab n Go 2:30 - 5 p.m.<br>Supper<br>5 - 6 p.m.<br>Nuggets<br>Wedges<br>No Grab n Go</div>'
  self.assertEqual(hall_meal(html,date(2026,12,11),'lunch')['items'],['Pizza','Salad Bar'])
  self.assertEqual(hall_meal(html,date(2026,12,11),'supper')['items'],['Nuggets','Wedges'])
  self.assertEqual(hall_meal(html,date(2026,12,12),'supper')['status'],'unavailable')
 def test_missing_supper(self):
  html='<div class="wysiwyg">December 11, 2026<br>Lunch<br>Pizza</div>'
  self.assertEqual(hall_meal(html,date(2026,12,11),'supper')['items'],['No supper listed'])
 def test_ocr_weekday_order(self):
  with self.assertRaises(ValueError): garden_days('MONDAY\nPasta\nFRIDAY\nBurritos')
 def test_supper_case_and_four_days(self):
  text='The Garden\nDinner 5:30pm to 7:00PM\n Monday\nBowl\n Tuesday\nSoup\n Wednesday\nPasta\n Thursday\nTaco'
  self.assertEqual(garden_days(text,['MONDAY','TUESDAY','WEDNESDAY','THURSDAY'])['THURSDAY'],['Taco'])
 def test_friday_supper_not_invented(self):
  soup=BeautifulSoup('<a href="/supper.pdf">Weekly Supper Menu</a>','html.parser')
  text='Monday\nBowl\nTuesday\nSoup\nWednesday\nPasta\nThursday\nTaco'
  with patch('update_menu.fetch',return_value=b'test'),patch('update_menu.garden_text',return_value=text):
   friday,state=garden_meal(soup,date(2026,12,11),'supper',{})
   self.assertEqual(friday['items'],['No supper listed'])
   thursday,_=garden_meal(soup,date(2026,12,10),'supper',{})
   self.assertEqual(thursday['items'],['Taco'])
 def test_ocr_footer(self):
  text='MONDAY\nPasta\nTUESDAY\nRice\nWEDNESDAY\nSoup\nee ee tee\nTHURSDAY\nBeans\nFRIDAY\nBurritos\nSe erg\nr'
  self.assertEqual(garden_days(text)['FRIDAY'],['Burritos'])
  self.assertEqual(garden_days(text)['WEDNESDAY'],['Soup'])
if __name__=='__main__': unittest.main()
