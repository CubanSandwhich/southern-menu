import unittest
from datetime import date
from update_menu import hall_lunch,garden_days
class MenuTests(unittest.TestCase):
    def test_date_and_meal_boundaries(self):
        html='<div class="wysiwyg">December 11, 2026<br>Breakfast<br>Eggs<br>Lunch<br>11:30 a.m. - 2:30 p.m.<br>Pizza<br>Salad Bar<br>Grab n Go 2:30 - 5 p.m.<br>Supper<br>Nuggets</div>'
        self.assertEqual(hall_lunch(html,date(2026,12,11))['items'],['Pizza','Salad Bar'])
        self.assertEqual(hall_lunch(html,date(2026,12,12))['status'],'unavailable')
    def test_ocr_weekday_order(self):
        with self.assertRaises(ValueError):garden_days('MONDAY\nPasta\nFRIDAY\nBurritos')
    def test_ocr_footer(self):
        text='MONDAY\nPasta\nTUESDAY\nRice\nWEDNESDAY\nSoup\nTHURSDAY\nBeans\nFRIDAY\nBurritos\nSe erg\nr'
        self.assertEqual(garden_days(text)['FRIDAY'],['Burritos'])
if __name__=='__main__':unittest.main()
